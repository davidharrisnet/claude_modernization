using System.Globalization;
using System.Text.RegularExpressions;
using System.Text.Json.Nodes;

namespace Fidelity;

// Compares recordings of the legacy and the upgraded app, scenario by scenario, after
// normalizing both with the target's mask file. Every comparison is one check, assigned to
// a layer, so equivalence can be reported per layer:
//   controller  final URL, redirect hops, final status, dialogs           (UI scenarios)
//   view        title, visible text, controls, buttons, links            (UI scenarios)
//   model       service call outcomes (model scenarios), each database table afterwards
//   security    the controller checks of scenarios whose layer is "security"
//
// Recording folder layout (one per side): <scenario>.ui.json | <scenario>.model.json,
// <scenario>.db.json, <scenario>.meta.json ({"started": ...}), baseline.db.json (the snapshot).
//
// Mask file:
// { "text": [ { "pattern": "...", "replace": "..." } ],          applied to every string
//   "runTimeDates": [ { "pattern": "...", "format": "..." } ],   dates at/after the scenario
//                                                                 start become <run-time>
//   "db": { "ignoreColumns": ["Table.Col"], "baselineColumns": ["Table.Col"] },
//   "model": { "ignoreFields": ["runtime"] } }
// baselineColumns are reported only as unchanged/changed against the snapshot (salted hashes,
// security stamps): the value itself legitimately differs between runs.
internal static class Comparer
{
    public static int Run(string scenariosDir, string legacyDir, string upgradeDir, string masksPath, string outPath, string only = null)
    {
        var masks = Json.Load(masksPath).AsObject();
        var checks = new JsonArray();
        // -only: a file-name wildcard (e.g. "u0[26]*"), to compare a subset of scenarios.
        var onlyRegex = only == null ? null : new Regex("^" + Regex.Escape(only).Replace("\\*", ".*").Replace("\\?", ".").Replace("\\[", "[") + "$", RegexOptions.IgnoreCase);
        var scenarioFiles = Directory.GetFiles(scenariosDir, "*.json", SearchOption.AllDirectories)
            .Where(f => onlyRegex == null || onlyRegex.IsMatch(Path.GetFileNameWithoutExtension(f)))
            .OrderBy(f => f, StringComparer.Ordinal);

        foreach (var file in scenarioFiles)
        {
            var scenario = Json.Load(file).AsObject();
            var name = (string)scenario["name"];
            var layer = (string)scenario["layer"] ?? "ui";
            var kind = scenario["calls"] != null ? "model" : "ui";
            var lPath = Path.Combine(legacyDir, $"{name}.{kind}.json");
            var uPath = Path.Combine(upgradeDir, $"{name}.{kind}.json");
            if (!File.Exists(lPath) || !File.Exists(uPath))
            {
                checks.Add(Check(name, layer == "security" ? "security" : (kind == "model" ? "model" : "controller"), "recording", false, File.Exists(lPath) ? "present" : "missing", File.Exists(uPath) ? "present" : "missing"));
                continue;
            }
            var lNorm = new Normalizer(masks, StartedOf(legacyDir, name));
            var uNorm = new Normalizer(masks, StartedOf(upgradeDir, name));

            if (kind == "ui") CompareUi(name, layer, Json.Load(lPath), Json.Load(uPath), lNorm, uNorm, checks);
            else CompareModel(name, Json.Load(lPath), Json.Load(uPath), lNorm, uNorm, masks, checks);

            var lDb = Path.Combine(legacyDir, $"{name}.db.json");
            var uDb = Path.Combine(upgradeDir, $"{name}.db.json");
            if (File.Exists(lDb) && File.Exists(uDb))
            {
                CompareDb(name, Json.Load(lDb).AsObject(), Json.Load(uDb).AsObject(),
                    Json.Load(Path.Combine(legacyDir, "baseline.db.json")).AsObject(),
                    Json.Load(Path.Combine(upgradeDir, "baseline.db.json")).AsObject(),
                    lNorm, uNorm, masks, checks);
            }
        }

        var summary = new JsonObject();
        foreach (var g in checks.Select(c => c.AsObject()).GroupBy(c => (string)c["layer"]).OrderBy(g => g.Key))
        {
            var total = g.Count();
            var passed = g.Count(c => (bool)c["match"]);
            summary[g.Key] = new JsonObject { ["checks"] = total, ["matched"] = passed, ["rate"] = Math.Round(100.0 * passed / total, 1) };
        }
        var totalAll = checks.Count;
        var passedAll = checks.Count(c => (bool)c["match"]);
        var report = new JsonObject
        {
            ["generated"] = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss"),
            ["summary"] = summary,
            ["total"] = new JsonObject { ["checks"] = totalAll, ["matched"] = passedAll },
            ["mismatches"] = new JsonArray(checks.Where(c => !(bool)c["match"]).Select(c => c.DeepClone()).ToArray()),
            ["checks"] = checks
        };
        File.WriteAllText(outPath, report.ToJsonString(Json.Options));
        Console.WriteLine($"{passedAll}/{totalAll} checks matched");
        foreach (var kv in summary) Console.WriteLine($"  {kv.Key,-11} {kv.Value["matched"]}/{kv.Value["checks"]}");
        return passedAll == totalAll ? 0 : 1;
    }

    private static DateTime StartedOf(string dir, string name)
    {
        var meta = Path.Combine(dir, $"{name}.meta.json");
        return File.Exists(meta) ? DateTime.Parse((string)Json.Load(meta)["started"], CultureInfo.InvariantCulture) : DateTime.MaxValue;
    }

    private static void CompareUi(string name, string layer, JsonNode l, JsonNode u, Normalizer ln, Normalizer un, JsonArray checks)
    {
        var lObs = l["observations"].AsArray();
        var uObs = u["observations"].AsArray();
        var controllerLayer = layer == "security" ? "security" : "controller";
        var count = Math.Max(lObs.Count, uObs.Count);
        for (var i = 0; i < count; i++)
        {
            var lo = i < lObs.Count ? lObs[i] : null;
            var uo = i < uObs.Count ? uObs[i] : null;
            var label = $"step {(lo ?? uo)["step"]}: {(lo ?? uo)["action"]}";
            if (lo == null || uo == null || lo["error"] != null || uo["error"] != null)
            {
                var le = lo == null ? "no observation" : (string)lo["error"] ?? "ok";
                var ue = uo == null ? "no observation" : (string)uo["error"] ?? "ok";
                checks.Add(Check(name, controllerLayer, label + " | step ran", le == ue, le, ue));
                continue;
            }
            var lc = ln.Normalize(ControllerView(lo));
            var uc = un.Normalize(ControllerView(uo));
            checks.Add(Check(name, controllerLayer, label + " | navigation", JsonNode.DeepEquals(lc, uc), lc, uc));
            var lp = ln.Normalize(lo["page"]);
            var up = un.Normalize(uo["page"]);
            foreach (var part in new[] { "title", "text", "controls", "buttons", "links" })
            {
                checks.Add(Check(name, "view", label + " | " + part, JsonNode.DeepEquals(lp[part], up[part]), lp[part], up[part]));
            }
        }
    }

    // What the controller contract promises for a step: where the user ends up, through
    // which redirects, with what status, and which dialogs were shown. In-place partial
    // updates (no document response) count as 200 on the same URL.
    private static JsonNode ControllerView(JsonNode o)
    {
        var responses = o["responses"].AsArray();
        var redirects = new JsonArray(responses.Where(r => (int)r["status"] >= 300 && (int)r["status"] < 400)
            .Select(r => (JsonNode)new JsonObject { ["status"] = (int)r["status"], ["location"] = (string)r["location"] }).ToArray());
        var final = responses.LastOrDefault(r => (int)r["status"] < 300 || (int)r["status"] >= 400);
        return new JsonObject
        {
            ["url"] = (string)o["url"],
            ["redirects"] = redirects,
            ["status"] = final != null ? (int)final["status"] : 200,
            ["dialogs"] = o["dialogs"].DeepClone()
        };
    }

    private static void CompareModel(string name, JsonNode l, JsonNode u, Normalizer ln, Normalizer un, JsonObject masks, JsonArray checks)
    {
        var ignore = masks["model"]?["ignoreFields"]?.AsArray().Select(x => (string)x).ToHashSet() ?? new HashSet<string>();
        var maskFields = masks["model"]?["maskFields"]?.AsObject();
        var lCalls = l["calls"].AsArray();
        var uCalls = u["calls"].AsArray();
        for (var i = 0; i < Math.Max(lCalls.Count, uCalls.Count); i++)
        {
            var lc = i < lCalls.Count ? ln.Normalize(MaskFields(Strip(lCalls[i], ignore), maskFields)) : null;
            var uc = i < uCalls.Count ? un.Normalize(MaskFields(Strip(uCalls[i], ignore), maskFields)) : null;
            var label = $"call {i}: {(string)(lCalls.ElementAtOrDefault(i) ?? uCalls[i])["call"]}";
            checks.Add(Check(name, "model", label, JsonNode.DeepEquals(lc, uc), lc, uc));
        }
    }

    private static JsonNode Strip(JsonNode n, HashSet<string> ignore)
    {
        var copy = n.DeepClone().AsObject();
        foreach (var f in ignore) copy.Remove(f);
        return copy;
    }

    // masks.model.maskFields: { "PasswordHash": "hash", "SecurityStamp": "value" } - wherever a
    // property with that name appears in a call result, its value is replaced: "hash" keeps
    // only the hash format version, "value" keeps only whether a value is present.
    private static JsonNode MaskFields(JsonNode n, JsonObject maskFields)
    {
        switch (n)
        {
            case JsonObject o:
                var r = new JsonObject();
                foreach (var kv in o)
                {
                    var rule = maskFields?[kv.Key];
                    if (rule != null && kv.Value != null)
                        r[kv.Key] = (string)rule == "hash" ? "<hash" + HashVersion((string)kv.Value) + ">" : "<value>";
                    else
                        r[kv.Key] = MaskFields(kv.Value, maskFields);
                }
                return r;
            case JsonArray a:
                return new JsonArray(a.Select(x => MaskFields(x, maskFields)).ToArray());
            default:
                return n?.DeepClone();
        }
    }

    private static void CompareDb(string name, JsonObject l, JsonObject u, JsonObject lBase, JsonObject uBase,
        Normalizer ln, Normalizer un, JsonObject masks, JsonArray checks)
    {
        var ignore = masks["db"]?["ignoreColumns"]?.AsArray().Select(x => (string)x).ToHashSet() ?? new HashSet<string>();
        var baselineCols = masks["db"]?["baselineColumns"]?.AsArray().Select(x => (string)x).ToHashSet() ?? new HashSet<string>();
        foreach (var table in l.Select(kv => kv.Key).Union(u.Select(kv => kv.Key)).OrderBy(t => t, StringComparer.Ordinal))
        {
            var lt = PrepareTable(table, l[table]?.AsArray(), lBase[table]?.AsArray(), ignore, baselineCols, ln);
            var ut = PrepareTable(table, u[table]?.AsArray(), uBase[table]?.AsArray(), ignore, baselineCols, un);
            var match = JsonNode.DeepEquals(lt, ut);
            checks.Add(Check(name, "model", "table " + table, match, match ? null : Diff(lt, ut), null));
        }
    }

    private static JsonNode PrepareTable(string table, JsonArray rows, JsonArray baseRows, HashSet<string> ignore, HashSet<string> baselineCols, Normalizer norm)
    {
        if (rows == null) return null;
        var result = new JsonArray();
        for (var i = 0; i < rows.Count; i++)
        {
            var row = rows[i].AsObject();
            var outRow = new JsonObject();
            foreach (var kv in row)
            {
                var key = table + "." + kv.Key;
                if (ignore.Contains(key)) continue;
                if (baselineCols.Contains(key))
                {
                    var before = FindBaseline(baseRows, row, kv.Key);
                    var now = (string)kv.Value;
                    outRow[kv.Key] = now == null ? null : before == null ? "<new" + HashVersion(now) + ">" : before == now ? "<unchanged>" : "<changed" + HashVersion(now) + ">";
                    continue;
                }
                outRow[kv.Key] = norm.Normalize(kv.Value?.DeepClone());
            }
            result.Add(outRow);
        }
        return result;
    }

    // ASP.NET Identity hashes start with a format byte (0x00 = Identity 2 / "V2",
    // 0x01 = V3); recording it shows whether a rewritten hash kept the legacy format.
    private static string HashVersion(string value)
    {
        try { var b = Convert.FromBase64String(value); return b.Length > 30 ? ":v" + b[0] : ""; } catch { return ""; }
    }

    private static string FindBaseline(JsonArray baseRows, JsonObject row, string column)
    {
        if (baseRows == null || row["Id"] == null) return null;
        var id = (string)row["Id"];
        var match = baseRows.FirstOrDefault(r => (string)r["Id"] == id);
        return match == null ? null : (string)match[column];
    }

    private static JsonNode Diff(JsonNode l, JsonNode u)
    {
        var la = l?.AsArray() ?? new JsonArray();
        var ua = u?.AsArray() ?? new JsonArray();
        var diffs = new JsonArray();
        for (var i = 0; i < Math.Max(la.Count, ua.Count) && diffs.Count < 10; i++)
        {
            var lr = i < la.Count ? la[i] : null;
            var ur = i < ua.Count ? ua[i] : null;
            if (!JsonNode.DeepEquals(lr, ur)) diffs.Add(new JsonObject { ["row"] = i, ["legacy"] = lr?.DeepClone(), ["upgrade"] = ur?.DeepClone() });
        }
        return new JsonObject { ["legacyRows"] = la.Count, ["upgradeRows"] = ua.Count, ["rows"] = diffs };
    }

    private static JsonObject Check(string scenario, string layer, string what, bool match, JsonNode legacy, JsonNode upgrade)
    {
        var c = new JsonObject { ["scenario"] = scenario, ["layer"] = layer, ["check"] = what, ["match"] = match };
        if (!match) { c["legacy"] = legacy?.DeepClone(); c["upgrade"] = upgrade?.DeepClone(); }
        return c;
    }

    private static JsonObject Check(string scenario, string layer, string what, bool match, string legacy, string upgrade)
        => Check(scenario, layer, what, match, (JsonNode)legacy, (JsonNode)upgrade);
}

// Applies the mask file to every string in a JSON tree.
internal sealed class Normalizer
{
    private readonly List<(Regex Pattern, string Replace)> _text = new();
    private readonly List<(Regex Pattern, string Format)> _dates = new();
    private readonly DateTime _threshold;

    public Normalizer(JsonObject masks, DateTime started)
    {
        foreach (var t in masks["text"]?.AsArray() ?? new JsonArray())
            _text.Add((new Regex((string)t["pattern"]), (string)t["replace"]));
        foreach (var d in masks["runTimeDates"]?.AsArray() ?? new JsonArray())
            _dates.Add((new Regex((string)d["pattern"]), (string)d["format"]));
        // Anything stamped from shortly before the scenario began onward was produced by the
        // run itself; its exact value depends on the clock, not on the application.
        _threshold = started == DateTime.MaxValue ? DateTime.MaxValue : started.AddMinutes(-1);
    }

    public JsonNode Normalize(JsonNode node)
    {
        switch (node)
        {
            case null: return null;
            case JsonObject o:
                var no = new JsonObject();
                foreach (var kv in o) no[kv.Key] = Normalize(kv.Value);
                return no;
            case JsonArray a:
                return new JsonArray(a.Select(Normalize).ToArray());
            case JsonValue v when v.TryGetValue<string>(out var s):
                return JsonValue.Create(NormalizeString(s));
            default:
                return node.DeepClone();
        }
    }

    private string NormalizeString(string s)
    {
        foreach (var (pattern, format) in _dates)
        {
            s = pattern.Replace(s, m =>
                DateTime.TryParseExact(m.Value, format, CultureInfo.InvariantCulture, DateTimeStyles.None, out var d) && d >= _threshold
                    ? "<run-time>" : m.Value);
        }
        foreach (var (pattern, replace) in _text) s = pattern.Replace(s, replace);
        return s;
    }
}
