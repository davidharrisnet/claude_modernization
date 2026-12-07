using System;
using System.Collections;
using System.Collections.Generic;
using System.Configuration;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

// Model-layer characterization runner: runs one scenario's service calls through reflection
// and writes what came back (return values and exceptions) as JSON.
//
//   ModelRunner -scenario <file.json> -out <result.json> -connection-name <name>
//               -connection "<connection string>" [-assembly <legacy dll>] [-root-type <type>]
//
// Scenario file: { "name": "...", "calls": [ { "type": "Ns.Service", "method": "Do",
//                  "args": [1, "x", null] }, ... ] }
// Each call gets a fresh instance (parameterless constructor) which is disposed afterwards,
// the way a page created and disposed its service per event.
internal static class Program
{
    private static string _assemblyDir;

    private static int Main(string[] argv)
    {
        var args = ParseArgs(argv);
        try
        {
            if (args.TryGetValue("assembly", out var asmPath))
            {
                // Legacy (.NET Framework) build: load the class library and its dependencies
                // from the folder it was built into.
                _assemblyDir = Path.GetDirectoryName(Path.GetFullPath(asmPath));
                AppDomain.CurrentDomain.AssemblyResolve += ResolveFromAssemblyDir;
                Assembly.LoadFrom(Path.GetFullPath(asmPath));
            }

            InjectConnectionString(args["connection-name"], args["connection"]);
            RegisterSqlClientFactory();

            var scenario = JObject.Parse(File.ReadAllText(args["scenario"]));
            var results = new JArray();
            foreach (JObject call in scenario["calls"])
            {
                results.Add(RunCall(call));
            }

            var output = new JObject
            {
                ["scenario"] = scenario["name"],
                ["runtime"] = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription,
                ["calls"] = results
            };
            File.WriteAllText(args["out"], output.ToString(Formatting.Indented));
            return 0;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            return 2;
        }
    }

    private static JObject RunCall(JObject call)
    {
        var typeName = (string)call["type"];
        var methodName = (string)call["method"];
        var jsonArgs = (JArray)call["args"] ?? new JArray();
        var record = new JObject { ["call"] = typeName + "." + methodName, ["args"] = jsonArgs.DeepClone() };

        var type = FindType(typeName);
        if (type == null) { record["error"] = "type not found"; return record; }

        var method = type.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static)
            .FirstOrDefault(m => m.Name == methodName && m.GetParameters().Length == jsonArgs.Count);
        if (method == null) { record["error"] = "method not found"; return record; }

        var parameters = method.GetParameters();
        var values = new object[parameters.Length];
        for (var i = 0; i < parameters.Length; i++)
        {
            values[i] = ConvertArg(jsonArgs[i], parameters[i].ParameterType);
        }

        object instance = null;
        try
        {
            if (!method.IsStatic) instance = Activator.CreateInstance(type);
            var result = method.Invoke(instance, values);
            record["result"] = method.ReturnType == typeof(void) ? JValue.CreateNull() : Snapshot(result, 0);
            record["outcome"] = "returned";
        }
        catch (TargetInvocationException ex)
        {
            var inner = ex.InnerException ?? ex;
            record["outcome"] = "threw";
            record["exception"] = inner.GetType().FullName;
            record["message"] = inner.Message;
        }
        finally
        {
            (instance as IDisposable)?.Dispose();
        }
        return record;
    }

    // A shallow, deterministic picture of a returned value: scalar properties of objects,
    // one level of nested objects by their scalar properties, collections as lists.
    // Navigation properties are not followed further, so lazy loading cannot change the shape.
    private static JToken Snapshot(object value, int depth)
    {
        if (value == null) return JValue.CreateNull();
        var t = value.GetType();
        if (IsScalar(t)) return Scalar(value);
        if (value is IDictionary dict)
        {
            var arr = new JArray();
            foreach (DictionaryEntry e in dict) arr.Add(new JObject { ["key"] = Snapshot(e.Key, depth + 1), ["value"] = Snapshot(e.Value, depth + 1) });
            return arr;
        }
        if (value is IEnumerable seq && !(value is string))
        {
            var arr = new JArray();
            foreach (var item in seq) arr.Add(depth >= 2 ? Scalar(item?.ToString()) : Snapshot(item, depth + 1));
            return arr;
        }
        var obj = new JObject { ["$type"] = BaseTypeName(t) };
        foreach (var p in t.GetProperties(BindingFlags.Public | BindingFlags.Instance).OrderBy(p => p.Name, StringComparer.Ordinal))
        {
            if (p.GetIndexParameters().Length > 0) continue;
            object v;
            try { v = p.GetValue(value); } catch (Exception ex) { obj[p.Name] = "<" + (ex.InnerException ?? ex).GetType().Name + ">"; continue; }
            if (v == null) { obj[p.Name] = JValue.CreateNull(); continue; }
            if (IsScalar(v.GetType())) obj[p.Name] = Scalar(v);
            else if (depth == 0 && !(v is IEnumerable)) obj[p.Name] = Snapshot(v, depth + 1);
            else if (depth == 0 && v is IEnumerable && !(v is string) && IsScalarSequence(v)) obj[p.Name] = Snapshot(v, depth + 1);
        }
        return obj;
    }

    // EF6 change-tracking proxies get generated type names; report the entity type instead.
    private static string BaseTypeName(Type t)
    {
        return t.Namespace == "System.Data.Entity.DynamicProxies" && t.BaseType != null ? t.BaseType.FullName : t.FullName;
    }

    private static bool IsScalarSequence(object v)
    {
        foreach (var item in (IEnumerable)v) return item == null || IsScalar(item.GetType());
        return true;
    }

    private static bool IsScalar(Type t)
    {
        t = Nullable.GetUnderlyingType(t) ?? t;
        return t.IsPrimitive || t.IsEnum || t == typeof(string) || t == typeof(decimal) || t == typeof(DateTime) || t == typeof(DateTimeOffset) || t == typeof(TimeSpan) || t == typeof(Guid);
    }

    private static JToken Scalar(object v)
    {
        switch (v)
        {
            case null: return JValue.CreateNull();
            case DateTime d: return d.ToString("yyyy-MM-ddTHH:mm:ss.fff", CultureInfo.InvariantCulture);
            // G17 prints every double exactly and identically on both runtimes ("R" does not:
            // .NET Core 3.0+ changed it to the shortest round-trippable form).
            case double x: return x.ToString("G17", CultureInfo.InvariantCulture);
            case float x: return x.ToString("G9", CultureInfo.InvariantCulture);
            case Enum e: return e.ToString();
            default: return JToken.FromObject(v);
        }
    }

    private static object ConvertArg(JToken token, Type target)
    {
        if (token == null || token.Type == JTokenType.Null) return null;
        var underlying = Nullable.GetUnderlyingType(target) ?? target;
        if (underlying.IsEnum) return Enum.Parse(underlying, token.ToString());
        return token.ToObject(underlying);
    }

    private static Type FindType(string fullName)
    {
        foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
        {
            var t = asm.GetType(fullName);
            if (t != null) return t;
        }
        // .NET 10 build: the referenced class library may not be loaded until first use.
        foreach (var file in Directory.GetFiles(AppContext.BaseDirectory, "*.dll"))
        {
            try
            {
                var t = Assembly.LoadFrom(file).GetType(fullName);
                if (t != null) return t;
            }
            catch { }
        }
        return null;
    }

    private static Assembly ResolveFromAssemblyDir(object sender, ResolveEventArgs e)
    {
        var path = Path.Combine(_assemblyDir, new AssemblyName(e.Name).Name + ".dll");
        return File.Exists(path) ? Assembly.LoadFrom(path) : null;
    }

    // ConfigurationManager's collections are read-only once loaded, so the connection string
    // is written into this process's own config file before anything reads configuration.
    // Runs are sequential (one scenario per process), so rewriting the file is safe.
    private static void InjectConnectionString(string name, string connectionString)
    {
#if NET
        var configFile = Assembly.GetEntryAssembly().Location + ".config";
#else
        var configFile = AppDomain.CurrentDomain.SetupInformation.ConfigurationFile;
#endif
        var doc = System.Xml.Linq.XDocument.Load(configFile);
        var strings = doc.Root.Element("connectionStrings");
        if (strings == null) { strings = new System.Xml.Linq.XElement("connectionStrings"); doc.Root.Add(strings); }
        strings.RemoveNodes();
        strings.Add(new System.Xml.Linq.XElement("add",
            new System.Xml.Linq.XAttribute("name", name),
            new System.Xml.Linq.XAttribute("connectionString", connectionString),
            new System.Xml.Linq.XAttribute("providerName", "System.Data.SqlClient")));
        doc.Save(configFile);
        if (ConfigurationManager.ConnectionStrings[name] == null) throw new InvalidOperationException("Connection string injection failed: " + configFile);
    }

    // .NET Framework registers ADO.NET providers in machine.config; .NET does not, and
    // EF6 looks the SQL Server provider up by its invariant name.
    private static void RegisterSqlClientFactory()
    {
#if NET
        var factoryType = Type.GetType("System.Data.SqlClient.SqlClientFactory, System.Data.SqlClient");
        if (factoryType != null)
        {
            var instance = (System.Data.Common.DbProviderFactory)factoryType.GetField("Instance").GetValue(null);
            System.Data.Common.DbProviderFactories.RegisterFactory("System.Data.SqlClient", instance);
        }
#endif
    }

    private static Dictionary<string, string> ParseArgs(string[] argv)
    {
        var d = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        for (var i = 0; i + 1 < argv.Length; i += 2) d[argv[i].TrimStart('-')] = argv[i + 1];
        return d;
    }
}
