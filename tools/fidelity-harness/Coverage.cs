using System.Text.Json.Nodes;

namespace Fidelity;

// fidelity coverage -inventory <inventory.json> -scenarios <dir> -out <file>
// Maps every inventory id (pages, services, rules) to the scenarios whose "covers" list it,
// and lists the ids no scenario exercises. Items of kind "unused" are reported separately.
internal static class Coverage
{
    public static int Run(string inventoryPath, string scenariosDir, string outPath)
    {
        var inventory = Json.Load(inventoryPath).AsObject();
        var items = new List<(string Group, string Id, string Complexity, bool Unused)>();
        foreach (var group in new[] { "pages", "services", "rules" })
        {
            foreach (var item in inventory[group]?.AsArray() ?? new JsonArray())
            {
                items.Add((group, (string)item["id"], (string)item["complexity"] ?? "", (string)item["kind"] == "unused"));
            }
        }

        var coveredBy = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var file in Directory.GetFiles(scenariosDir, "*.json", SearchOption.AllDirectories).OrderBy(f => f, StringComparer.Ordinal))
        {
            var s = Json.Load(file).AsObject();
            foreach (var c in s["covers"]?.AsArray() ?? new JsonArray())
            {
                var id = (string)c;
                if (!coveredBy.TryGetValue(id, out var list)) coveredBy[id] = list = new List<string>();
                list.Add((string)s["name"]);
            }
        }

        var result = new JsonObject();
        var groups = new JsonObject();
        foreach (var g in items.Where(i => !i.Unused).GroupBy(i => i.Group))
        {
            var total = g.Count();
            var covered = g.Count(i => coveredBy.ContainsKey(i.Id));
            groups[g.Key] = new JsonObject { ["items"] = total, ["covered"] = covered, ["rate"] = Math.Round(100.0 * covered / total, 1) };
        }
        var live = items.Where(i => !i.Unused).ToList();
        result["summary"] = groups;
        result["total"] = new JsonObject { ["items"] = live.Count, ["covered"] = live.Count(i => coveredBy.ContainsKey(i.Id)) };
        result["uncovered"] = new JsonArray(live.Where(i => !coveredBy.ContainsKey(i.Id)).Select(i => (JsonNode)(i.Group + ": " + i.Id)).ToArray());
        result["unused"] = new JsonArray(items.Where(i => i.Unused).Select(i => (JsonNode)i.Id).ToArray());
        result["unknownIds"] = new JsonArray(coveredBy.Keys.Where(k => items.All(i => i.Id != k)).OrderBy(k => k).Select(k => (JsonNode)k).ToArray());
        result["byItem"] = new JsonObject(items.Select(i => new KeyValuePair<string, JsonNode>(i.Id,
            new JsonArray((coveredBy.TryGetValue(i.Id, out var l) ? l : new List<string>()).Select(x => (JsonNode)x).ToArray()))));
        File.WriteAllText(outPath, result.ToJsonString(Json.Options));
        Console.WriteLine($"coverage: {result["total"]["covered"]}/{result["total"]["items"]} inventory items exercised");
        foreach (var u in result["uncovered"].AsArray()) Console.WriteLine("  uncovered " + u);
        foreach (var u in result["unknownIds"].AsArray()) Console.WriteLine("  covers id not in inventory: " + u);
        return 0;
    }
}
