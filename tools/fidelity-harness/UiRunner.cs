using System.Text.Json.Nodes;
using Microsoft.Playwright;

namespace Fidelity;

// Drives one browser scenario and records, after every navigating step (goto, click,
// select), what the user could observe:
//   controller  final URL, the document responses and redirects the step caused, dialogs
//   view        a model of the visible page: title, visible text, visible form controls
//               (id, type, value, options), visible links and buttons
// Hidden inputs are not recorded (ViewState, anti-forgery tokens): they are plumbing, not
// something a user sees or acts on.
//
// Step kinds: {"goto": "/path"}, {"fill": "<selector>", "value": "..."},
// {"select": "<selector>", "value": "<option value>"}, {"click": "<selector>"},
// {"check": "<selector>"}, {"regoto": true} (GET the current URL again),
// {"newContext": true} (fresh cookies). Any step may carry "capture": false.
internal static class UiRunner
{
    private const string PageModelScript = @"() => {
  const visible = el => {
    if (!(el.offsetWidth || el.offsetHeight || el.getClientRects().length)) return false;
    const s = getComputedStyle(el);
    return s.visibility !== 'hidden' && s.display !== 'none';
  };
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const href = a => { try { const u = new URL(a.href, location.href); return u.origin === location.origin ? u.pathname + u.search : u.href; } catch { return a.getAttribute('href'); } };
  const controls = [...document.querySelectorAll('input, select, textarea')]
    .filter(e => e.type !== 'hidden' && e.type !== 'submit' && e.type !== 'button' && visible(e))
    .map(e => {
      const c = { tag: e.tagName.toLowerCase(), type: e.type || '', id: e.id || '' };
      if (e.tagName === 'SELECT') c.options = [...e.options].map(o => ({ text: norm(o.text), value: o.value, selected: o.selected }));
      else if (e.type === 'checkbox' || e.type === 'radio') c.checked = e.checked;
      else c.value = e.value;
      return c;
    });
  const buttons = [...document.querySelectorAll('input[type=submit], input[type=button], button')]
    .filter(visible).map(b => norm(b.tagName === 'INPUT' ? b.value : b.innerText));
  const links = [...document.querySelectorAll('a[href]')].filter(visible)
    .map(a => ({ text: norm(a.innerText), href: href(a) }));
  return JSON.stringify({ title: norm(document.title), text: norm(document.body ? document.body.innerText : ''), controls, buttons, links });
}";

    public static async Task<JsonObject> RunAsync(string scenarioPath, string baseUrl, string channel)
    {
        var scenario = Json.Load(scenarioPath).AsObject();
        var steps = scenario["steps"].AsArray();
        var observations = new JsonArray();
        var started = DateTime.Now;

        using var playwright = await Playwright.CreateAsync();
        await using var browser = await playwright.Chromium.LaunchAsync(new BrowserTypeLaunchOptions { Channel = channel, Headless = true });

        IBrowserContext context = null;
        IPage page = null;
        var responses = new List<JsonObject>();
        var dialogs = new List<string>();

        async Task NewContextAsync()
        {
            if (context != null) await context.CloseAsync();
            Volatile.Write(ref _inFlight, 0);
            // Fixed locale and time zone so dates render the same way for both apps.
            context = await browser.NewContextAsync(new BrowserNewContextOptions { BaseURL = baseUrl, Locale = "en-US", TimezoneId = "America/New_York", ViewportSize = new ViewportSize { Width = 1280, Height = 900 } });
            page = await context.NewPageAsync();
            // Background requests (XHR/fetch) in flight: how an in-place partial postback
            // (UpdatePanel or its replacement) is waited for. Playwright's network-idle state
            // does not cover requests made after the page has loaded.
            static bool Background(IRequest r) => r.ResourceType is "xhr" or "fetch";
            page.Request += (_, r) => { if (Background(r)) Interlocked.Increment(ref _inFlight); };
            page.RequestFinished += (_, r) => { if (Background(r)) Interlocked.Decrement(ref _inFlight); };
            page.RequestFailed += (_, r) => { if (Background(r)) Interlocked.Decrement(ref _inFlight); };
            page.Response += (_, r) =>
            {
                if (!r.Request.IsNavigationRequest || r.Frame != page.MainFrame) return;
                var entry = new JsonObject { ["status"] = r.Status, ["method"] = r.Request.Method, ["path"] = PathOf(r.Url, baseUrl) };
                if (r.Status >= 300 && r.Status < 400 && r.Headers.TryGetValue("location", out var loc)) entry["location"] = PathOf(new Uri(new Uri(r.Url), loc).ToString(), baseUrl);
                lock (responses) responses.Add(entry);
            };
            // Confirmation dialogs (e.g. "Are you sure?") are accepted, as a user going ahead would.
            page.Dialog += async (_, d) => { lock (dialogs) dialogs.Add(d.Type + ": " + d.Message); await d.AcceptAsync(); };
        }

        await NewContextAsync();
        for (var i = 0; i < steps.Count; i++)
        {
            var step = steps[i].AsObject();
            lock (responses) responses.Clear();
            lock (dialogs) dialogs.Clear();
            string action;
            var capture = step["capture"]?.GetValue<bool>() ?? true;
            try
            {
                if (step["newContext"] != null) { await NewContextAsync(); continue; }
                if (step["goto"] != null)
                {
                    action = "goto " + step["goto"];
                    await page.GotoAsync((string)step["goto"]);
                }
                else if (step["regoto"] != null)
                {
                    // A fresh GET of the current URL (after a post), e.g. reopening a link.
                    action = "regoto";
                    await page.GotoAsync(page.Url);
                }
                else if (step["fill"] != null)
                {
                    await page.FillAsync((string)step["fill"], (string)step["value"] ?? "");
                    continue;
                }
                else if (step["check"] != null)
                {
                    await page.CheckAsync((string)step["check"]);
                    continue;
                }
                else if (step["select"] != null)
                {
                    action = "select " + step["select"] + " = " + step["value"];
                    await page.SelectOptionAsync((string)step["select"], new SelectOptionValue { Value = (string)step["value"] });
                }
                else if (step["click"] != null)
                {
                    action = "click " + step["click"];
                    await page.ClickAsync((string)step["click"]);
                }
                else throw new InvalidOperationException("unknown step " + step.ToJsonString());

                await SettleAsync(page);
            }
            catch (Exception ex)
            {
                observations.Add(new JsonObject { ["step"] = i, ["action"] = step.ToJsonString(), ["error"] = ex.GetType().Name + ": " + FirstLine(ex.Message) });
                continue;
            }

            if (!capture) continue;
            // Returned as a JSON string so Playwright's own object serialization adds nothing.
            var model = await page.EvaluateAsync<string>(PageModelScript);
            JsonArray navs;
            lock (responses) navs = new JsonArray(responses.Select(r => (JsonNode)r.DeepClone()).ToArray());
            JsonArray dlg;
            lock (dialogs) dlg = new JsonArray(dialogs.Select(d => (JsonNode)d).ToArray());
            observations.Add(new JsonObject
            {
                ["step"] = i,
                ["action"] = action,
                ["url"] = PathOf(page.Url, baseUrl),
                ["responses"] = navs,
                ["dialogs"] = dlg,
                ["page"] = JsonNode.Parse(model)
            });
        }

        await context.CloseAsync();
        return new JsonObject
        {
            ["scenario"] = (string)scenario["name"],
            ["baseUrl"] = baseUrl,
            ["started"] = started.ToString("yyyy-MM-ddTHH:mm:ss"),
            ["observations"] = observations
        };
    }

    private static int _inFlight;

    // Waits for whatever the step started: a full navigation, an in-place partial update
    // (Web Forms UpdatePanel / its replacement), or nothing. Done = the page has loaded and no
    // request has been in flight for 500 ms (up to 30 s).
    private static async Task SettleAsync(IPage page)
    {
        await page.WaitForTimeoutAsync(300);
        try { await page.WaitForLoadStateAsync(LoadState.Load, new PageWaitForLoadStateOptions { Timeout = 30000 }); } catch (TimeoutException) { }
        var quietSince = DateTime.UtcNow;
        var deadline = DateTime.UtcNow.AddSeconds(30);
        while (DateTime.UtcNow < deadline)
        {
            if (Volatile.Read(ref _inFlight) > 0) quietSince = DateTime.UtcNow;
            else if ((DateTime.UtcNow - quietSince).TotalMilliseconds >= 500) break;
            await page.WaitForTimeoutAsync(50);
        }
        try { await page.WaitForLoadStateAsync(LoadState.Load, new PageWaitForLoadStateOptions { Timeout = 30000 }); } catch (TimeoutException) { }
    }

    private static string PathOf(string url, string baseUrl)
    {
        if (!Uri.TryCreate(url, UriKind.Absolute, out var u)) return url;
        var b = new Uri(baseUrl);
        return u.Host == b.Host && u.Port == b.Port ? u.PathAndQuery : url;
    }

    private static string FirstLine(string s) => s.Split('\n')[0].Trim();
}
