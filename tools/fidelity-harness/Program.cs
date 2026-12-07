using System.Text.Json;
using System.Text.Json.Nodes;

namespace Fidelity;

// fidelity ui      -scenario <file> -base-url <url> -out <file> [-browser msedge]
// fidelity dbdump  -connection "<cs>" -out <file>
// fidelity compare -scenarios <dir> -legacy <dir> -upgrade <dir> -masks <file> -out <file>
internal static class Program
{
    private static async Task<int> Main(string[] argv)
    {
        if (argv.Length == 0) { Console.Error.WriteLine("usage: fidelity ui|dbdump|compare ..."); return 2; }
        var args = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        for (var i = 1; i + 1 < argv.Length; i += 2) args[argv[i].TrimStart('-')] = argv[i + 1];
        try
        {
            switch (argv[0])
            {
                case "ui":
                    var result = await UiRunner.RunAsync(args["scenario"], args["base-url"], args.GetValueOrDefault("browser", "msedge"));
                    await File.WriteAllTextAsync(args["out"], result.ToJsonString(Json.Options));
                    return 0;
                case "dbdump":
                    await File.WriteAllTextAsync(args["out"], (await DbDump.DumpAsync(args["connection"])).ToJsonString(Json.Options));
                    return 0;
                case "compare":
                    return Comparer.Run(args["scenarios"], args["legacy"], args["upgrade"], args["masks"], args["out"], args.GetValueOrDefault("only"));
                case "coverage":
                    return Coverage.Run(args["inventory"], args["scenarios"], args["out"]);
                case "structure":
                    return Structure.Run(args["legacy"], args["upgrade"], args["map"], args["out"]);
                default:
                    Console.Error.WriteLine("unknown command " + argv[0]);
                    return 2;
            }
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            return 2;
        }
    }
}

internal static class Json
{
    public static readonly JsonSerializerOptions Options = new() { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping };
    public static JsonNode Load(string path) => JsonNode.Parse(File.ReadAllText(path));
}
