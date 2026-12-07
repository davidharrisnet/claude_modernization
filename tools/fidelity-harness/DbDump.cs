using System.Globalization;
using System.Text.Json.Nodes;
using Microsoft.Data.SqlClient;

namespace Fidelity;

// Dumps every user table: { "Table": [ { "Col": "value", ... }, ... ] }, rows ordered by
// primary key (all columns when there is none). Values are written as invariant strings so
// two dumps compare exactly.
internal static class DbDump
{
    public static async Task<JsonObject> DumpAsync(string connectionString)
    {
        var result = new JsonObject();
        await using var conn = new SqlConnection(connectionString);
        await conn.OpenAsync();

        var tables = new List<(string Schema, string Name)>();
        await using (var cmd = new SqlCommand("SELECT s.name, t.name FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id WHERE t.is_ms_shipped = 0 ORDER BY s.name, t.name", conn))
        await using (var r = await cmd.ExecuteReaderAsync())
            while (await r.ReadAsync()) tables.Add((r.GetString(0), r.GetString(1)));

        foreach (var (schema, name) in tables)
        {
            var keys = new List<string>();
            await using (var cmd = new SqlCommand(@"SELECT c.name FROM sys.indexes i
                JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                WHERE i.is_primary_key = 1 AND i.object_id = OBJECT_ID(@t) ORDER BY ic.key_ordinal", conn))
            {
                cmd.Parameters.AddWithValue("@t", $"[{schema}].[{name}]");
                await using var r = await cmd.ExecuteReaderAsync();
                while (await r.ReadAsync()) keys.Add(r.GetString(0));
            }
            var orderBy = keys.Count > 0 ? string.Join(", ", keys.Select(k => $"[{k}]")) : "1";
            var rows = new JsonArray();
            await using (var cmd = new SqlCommand($"SELECT * FROM [{schema}].[{name}] ORDER BY {orderBy}", conn))
            await using (var r = await cmd.ExecuteReaderAsync())
            {
                while (await r.ReadAsync())
                {
                    var row = new JsonObject();
                    for (var c = 0; c < r.FieldCount; c++) row[r.GetName(c)] = Format(r.GetValue(c));
                    rows.Add(row);
                }
            }
            result[schema == "dbo" ? name : schema + "." + name] = rows;
        }
        return result;
    }

    private static JsonNode Format(object v) => v switch
    {
        DBNull => null,
        DateTime d => d.ToString("yyyy-MM-ddTHH:mm:ss.fff", CultureInfo.InvariantCulture),
        DateTimeOffset d => d.ToString("yyyy-MM-ddTHH:mm:ss.fffzzz", CultureInfo.InvariantCulture),
        byte[] b => Convert.ToBase64String(b),
        bool b => b,
        IFormattable f => f.ToString(null, CultureInfo.InvariantCulture),
        _ => v.ToString()
    };
}
