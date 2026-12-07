using System.Text.Json.Nodes;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Fidelity;

// fidelity structure -legacy <dir> -upgrade <dir> -map <structure-map.json> -out <file>
//
// Verification (not validation): checks the upgraded source against the legacy source's
// structure with Roslyn (syntax only, no build needed), per the paper's invariant "every
// public method in the source has exactly one counterpart in the output".
//
//   1. Every legacy class has a counterpart: same name, or the one named in map.types
//      (e.g. a Web Forms page class -> its controller), or is listed in map.removed with a
//      reason.
//   2. Every public/protected method and property of a legacy class exists exactly once in
//      its counterpart, by name (overloads counted). For mapped page classes, event handlers
//      are matched by name against the controller's methods; map.memberRenames covers the
//      reviewed exceptions (e.g. Page_Load -> Index).
//   3. Every upgraded class that has no legacy counterpart must be listed in map.added with a
//      reason; anything else is reported as invented structure.
//
// map: { "types": { "LegacyName": "UpgradeName" }, "removed": { "LegacyName": "reason" },
//        "added": { "UpgradeName": "reason" }, "memberRenames": { "Legacy.Member": "Upgrade.Member" },
//        "removedMembers": { "Legacy.Member": "reason" }, "exclude": ["path fragment", ...] }
internal static class Structure
{
    private sealed record TypeInfo(string Name, string File, Dictionary<string, int> Members);

    public static int Run(string legacyDir, string upgradeDir, string mapPath, string outPath)
    {
        var map = Json.Load(mapPath).AsObject();
        var exclude = map["exclude"]?.AsArray().Select(x => (string)x).ToList() ?? new List<string>();
        var legacy = Collect(legacyDir, exclude);
        var upgrade = Collect(upgradeDir, exclude);
        var typeMap = Obj(map["types"]);
        var removed = Obj(map["removed"]);
        var added = Obj(map["added"]);
        var renames = Obj(map["memberRenames"]);
        var removedMembers = Obj(map["removedMembers"]);

        var findings = new JsonArray();
        var checkedTypes = 0; var checkedMembers = 0; var matchedMembers = 0;
        var counterparts = new HashSet<string>(StringComparer.Ordinal);

        foreach (var lt in legacy.Values.OrderBy(t => t.Name, StringComparer.Ordinal))
        {
            checkedTypes++;
            if (removed.TryGetValue(lt.Name, out var why))
            {
                findings.Add(F("removed-by-design", lt.Name, why, true));
                continue;
            }
            var target = typeMap.TryGetValue(lt.Name, out var mapped) ? mapped : lt.Name;
            if (!upgrade.TryGetValue(target, out var ut))
            {
                findings.Add(F("missing-type", lt.Name, "no counterpart '" + target + "' in the upgrade", false));
                continue;
            }
            counterparts.Add(target);
            foreach (var (member, count) in lt.Members.OrderBy(m => m.Key, StringComparer.Ordinal))
            {
                checkedMembers++;
                var key = lt.Name + "." + member;
                if (removedMembers.TryGetValue(key, out var reason))
                {
                    matchedMembers++;
                    findings.Add(F("member-removed-by-design", key, reason, true));
                    continue;
                }
                var targetMember = member;
                if (renames.TryGetValue(key, out var renamed)) targetMember = renamed.Split('.').Last();
                ut.Members.TryGetValue(targetMember, out var upCount);
                if (upCount == count) { matchedMembers++; continue; }
                findings.Add(F(upCount == 0 ? "missing-member" : "member-count-differs", key,
                    $"legacy {count}, upgrade {upCount} ('{target}.{targetMember}')", false));
            }
        }

        // Members an upgraded counterpart has that none of its legacy classes had.
        var addedMembers = Obj(map["addedMembers"]);
        foreach (var target in counterparts.OrderBy(x => x, StringComparer.Ordinal))
        {
            var expected = new HashSet<string>(StringComparer.Ordinal);
            foreach (var lt in legacy.Values.Where(l => (typeMap.TryGetValue(l.Name, out var m) ? m : l.Name) == target && !removed.ContainsKey(l.Name)))
            {
                foreach (var member in lt.Members.Keys)
                {
                    expected.Add(renames.TryGetValue(lt.Name + "." + member, out var r) ? r.Split('.').Last() : member);
                }
            }
            foreach (var member in upgrade[target].Members.Keys.Where(k => !expected.Contains(k)).OrderBy(k => k, StringComparer.Ordinal))
            {
                var key = target + "." + member;
                if (addedMembers.TryGetValue(key, out var reason)) findings.Add(F("member-added-reviewed", key, reason, true));
                else findings.Add(F("invented-member", key, "member not in the legacy class and not on the reviewed list", false));
            }
        }

        foreach (var ut in upgrade.Values.OrderBy(t => t.Name, StringComparer.Ordinal))
        {
            if (counterparts.Contains(ut.Name)) continue;
            if (added.TryGetValue(ut.Name, out var reason)) findings.Add(F("added-reviewed", ut.Name, reason, true));
            else findings.Add(F("invented-type", ut.Name, "new class not on the reviewed list (" + ut.File + ")", false));
        }

        var problems = findings.Count(f => !(bool)f["ok"]);
        var report = new JsonObject
        {
            ["legacyTypes"] = checkedTypes,
            ["legacyMembers"] = checkedMembers,
            ["membersWithCounterpart"] = matchedMembers,
            ["upgradeTypes"] = upgrade.Count,
            ["problems"] = problems,
            ["findings"] = findings
        };
        File.WriteAllText(outPath, report.ToJsonString(Json.Options));
        Console.WriteLine($"structure: {checkedTypes} legacy classes, {matchedMembers}/{checkedMembers} members with exactly one counterpart, {problems} problem(s)");
        foreach (var f in findings.Where(f => !(bool)f["ok"])) Console.WriteLine($"  {f["kind"]}: {f["name"]} - {f["detail"]}");
        return problems == 0 ? 0 : 1;
    }

    private static Dictionary<string, TypeInfo> Collect(string dir, List<string> exclude)
    {
        var types = new Dictionary<string, TypeInfo>(StringComparer.Ordinal);
        foreach (var file in Directory.GetFiles(dir, "*.cs", SearchOption.AllDirectories))
        {
            var rel = Path.GetRelativePath(dir, file).Replace('\\', '/');
            if (rel.Contains("/obj/") || rel.Contains("/bin/") || rel.StartsWith("obj/") || exclude.Any(e => rel.Contains(e))) continue;
            var root = CSharpSyntaxTree.ParseText(File.ReadAllText(file)).GetRoot();
            foreach (var t in root.DescendantNodes().OfType<TypeDeclarationSyntax>())
            {
                if (t.Parent is TypeDeclarationSyntax) continue; // nested types travel with their parent
                var name = t.Identifier.Text;
                if (!types.TryGetValue(name, out var info)) types[name] = info = new TypeInfo(name, rel, new Dictionary<string, int>(StringComparer.Ordinal));
                foreach (var m in t.Members)
                {
                    // Pages (and the controllers that replaced them): every method counts, since
                    // event handlers and their helpers are the page's behavior.
                    var isPage = t.BaseList?.Types.Any(b => b.ToString() is "Page" or "MasterPage" or "System.Web.UI.Page" or "System.Web.UI.MasterPage" or "System.Web.UI.UserControl" or "Controller" or "PageController") == true;
                    var mods = m.Modifiers.Select(x => x.Text).ToList();
                    var visible = mods.Contains("public") || (mods.Contains("protected") && !mods.Contains("private"));
                    if (!visible && !(isPage && m is MethodDeclarationSyntax)) continue;
                    string memberName = m switch
                    {
                        MethodDeclarationSyntax md => md.Identifier.Text,
                        PropertyDeclarationSyntax pd => pd.Identifier.Text,
                        ConstructorDeclarationSyntax => ".ctor",
                        FieldDeclarationSyntax fd when mods.Contains("const") || mods.Contains("static") => string.Join(",", fd.Declaration.Variables.Select(v => v.Identifier.Text)),
                        _ => null
                    };
                    if (memberName == null) continue;
                    info.Members[memberName] = info.Members.TryGetValue(memberName, out var c) ? c + 1 : 1;
                }
            }
        }
        return types;
    }

    private static Dictionary<string, string> Obj(JsonNode n) =>
        // "_why" / "_about" keys are reviewer comments, not entries.
        n is JsonObject o ? o.Where(kv => kv.Key != "_why" && kv.Key != "_about").ToDictionary(kv => kv.Key, kv => (string)kv.Value, StringComparer.Ordinal) : new Dictionary<string, string>();

    private static JsonObject F(string kind, string name, string detail, bool ok) =>
        new() { ["kind"] = kind, ["name"] = name, ["detail"] = detail, ["ok"] = ok };
}
