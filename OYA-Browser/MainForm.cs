using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System.Drawing;

namespace OYABrowser;

public sealed class MainForm : Form
{
    private readonly TabControl tabs = new();
    private readonly TextBox address = new();
    private readonly Label status = new();
    private readonly Color dark = Color.FromArgb(18,18,22);
    private readonly Color bar = Color.FromArgb(27,27,33);
    private readonly Color surface = Color.FromArgb(43,43,51);
    private readonly Color red = Color.FromArgb(225,39,57);

    private const string Dashboard = """
<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OYA Browser</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;font-family:Segoe UI,Arial;color:#f6f6f7;background:radial-gradient(ellipse at 78% 10%,#54212b 0,transparent 36%),linear-gradient(145deg,#11141b,#25202a 55%,#090a0e);background-attachment:fixed}
.wrap{max-width:1120px;margin:auto;padding:7vh 28px 50px}.brand{text-align:center;margin-bottom:24px}.logo{font-size:48px;font-weight:850;letter-spacing:9px;text-shadow:0 0 26px #e32636}.sub{font-size:11px;letter-spacing:5px;color:#c6c6ca}
.search{max-width:720px;margin:26px auto 46px;display:flex;padding:7px;border-radius:32px;background:#f5f5f6;box-shadow:0 15px 55px #0008}.search input{flex:1;min-width:0;border:0;outline:0;background:transparent;color:#202027;padding:12px 18px;font-size:16px}.search button{border:0;border-radius:25px;background:#dc2639;color:white;padding:0 25px;font-weight:700;cursor:pointer}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:15px}.card{background:#1d1e25d9;border:1px solid #ffffff20;border-radius:16px;padding:19px;backdrop-filter:blur(15px);box-shadow:0 12px 36px #0004;min-height:120px}h3{margin:0 0 13px;font-size:12px;letter-spacing:1.6px;color:#ff6674}.clock{font-size:30px;font-weight:700}.muted{font-size:12px;color:#b6b6be;line-height:1.6}
.links{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.link{display:block;text-decoration:none;color:#f4f4f5;text-align:center;padding:17px 8px;background:#ffffff0b;border:1px solid #ffffff1c;border-radius:13px;transition:.16s}.link:hover{border-color:#e32636;background:#e3263626;transform:translateY(-2px)}.ico{display:block;font-size:25px;margin-bottom:7px}
@media(max-width:800px){.grid{grid-template-columns:repeat(2,1fr)}}@media(max-width:520px){.grid{grid-template-columns:1fr}.links{grid-template-columns:repeat(2,1fr)}}
</style></head><body><main class="wrap"><div class="brand"><div class="logo">OYA</div><div class="sub">BROWSER</div></div>
<form class="search" action="https://www.google.com/search" method="get"><input name="q" autofocus placeholder="Google'da veya web'de ara..."><button>ARA</button></form>
<div class="grid"><section class="card"><h3>SAAT & TARİH</h3><div class="clock" id="clock">--:--</div><div class="muted" id="date"></div></section>
<section class="card"><h3>HIZLI NOT</h3><div class="muted">Favori sitelerine hızlıca ulaş. Arama yapmak için üstteki alanı kullan.</div></section>
<section class="card"><h3>OYA BROWSER</h3><div class="muted">Chromium tabanlı, sade ve kişiselleştirilebilir tarayıcı deneyimi.</div></section>
<section class="card"><h3>KISAYOLLAR</h3><div class="muted">Ctrl + L adres çubuğu · Ctrl + T yeni sekme · Ctrl + W sekmeyi kapat</div></section></div>
<section class="card" style="margin-top:16px"><h3>HIZLI ERİŞİM</h3><div class="links"><a class="link" href="https://www.google.com"><span class="ico">⌕</span>Google</a><a class="link" href="https://www.youtube.com"><span class="ico">▶</span>YouTube</a><a class="link" href="https://github.com"><span class="ico">⌘</span>GitHub</a><a class="link" href="https://www.wikipedia.org"><span class="ico">W</span>Wikipedia</a></div></section></main>
<script>function update(){let d=new Date();document.getElementById('clock').textContent=d.toLocaleTimeString('tr-TR',{hour:'2-digit',minute:'2-digit'});document.getElementById('date').textContent=d.toLocaleDateString('tr-TR',{weekday:'long',day:'numeric',month:'long',year:'numeric'});}update();setInterval(update,1000);</script></body></html>
""";

    public MainForm()
    {
        Text = "OYA Browser";
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(900,600);
        Size = new Size(1280,820);
        BackColor = dark; ForeColor = Color.White; Font = new Font("Segoe UI",9F);
        BuildLayout();
        Shown += async (_,_) => await AddTabAsync();
        KeyPreview = true;
        KeyDown += async (_,e) =>
        {
            if(e.Control && e.KeyCode==Keys.T){e.SuppressKeyPress=true;await AddTabAsync();}
            else if(e.Control && e.KeyCode==Keys.W){e.SuppressKeyPress=true;CloseTab();}
            else if(e.Control && e.KeyCode==Keys.L){e.SuppressKeyPress=true;address.Focus();address.SelectAll();}
            else if(e.Control && e.KeyCode==Keys.R){e.SuppressKeyPress=true;Current()?.Reload();}
        };
    }

    private Button MakeButton(string text,int width=38)
    {
        var b=new Button{Text=text,Width=width,Height=32,Margin=new Padding(3),FlatStyle=FlatStyle.Flat,BackColor=surface,ForeColor=Color.White,Cursor=Cursors.Hand};
        b.FlatAppearance.BorderColor=Color.FromArgb(65,65,74);b.FlatAppearance.MouseOverBackColor=Color.FromArgb(78,34,42);return b;
    }

    private void BuildLayout()
    {
        var top=new Panel{Dock=DockStyle.Top,Height=88,BackColor=bar,Padding=new Padding(8)};
        var row=new FlowLayoutPanel{Dock=DockStyle.Top,Height=40,WrapContents=false};
        var back=MakeButton("‹");var forward=MakeButton("›");var reload=MakeButton("↻");var home=MakeButton("⌂");var go=MakeButton("Git",54);var plus=MakeButton("+");var close=MakeButton("×");
        address.Width=610;address.Height=32;address.Margin=new Padding(6,3,6,3);address.BackColor=surface;address.ForeColor=Color.White;address.BorderStyle=BorderStyle.FixedSingle;address.Font=new Font("Segoe UI",10);address.PlaceholderText="Ara veya adres gir";
        row.Controls.AddRange(new Control[]{back,forward,reload,home,address,go,plus,close});top.Controls.Add(row);
        var line=new Panel{Dock=DockStyle.Bottom,Height=3,BackColor=red};status.Dock=DockStyle.Bottom;status.Height=22;status.ForeColor=Color.Silver;status.Text="OYA Browser · Chromium motoru";status.TextAlign=ContentAlignment.MiddleLeft;top.Controls.Add(status);top.Controls.Add(line);

        var side=new FlowLayoutPanel{Dock=DockStyle.Left,Width=54,FlowDirection=FlowDirection.TopDown,WrapContents=false,BackColor=Color.FromArgb(22,22,27),Padding=new Padding(6,12,6,6)};
        var sideHome=MakeButton("⌂",40);var sideFav=MakeButton("☆",40);var sideHistory=MakeButton("◷",40);side.Controls.AddRange(new Control[]{sideHome,sideFav,sideHistory});
        tabs.Dock=DockStyle.Fill;tabs.Padding=new Point(16,5);
        Controls.Add(tabs);Controls.Add(side);Controls.Add(top);top.BringToFront();

        back.Click+=(_,_)=>Current()?.GoBack();forward.Click+=(_,_)=>Current()?.GoForward();reload.Click+=(_,_)=>Current()?.Reload();
        home.Click+=async(_,_)=>await GoHomeAsync();go.Click+=async(_,_)=>await NavigateAsync();plus.Click+=async(_,_)=>await AddTabAsync();close.Click+=(_,_)=>CloseTab();
        address.KeyDown+=async(_,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;await NavigateAsync();}};
        sideHome.Click+=async(_,_)=>await GoHomeAsync();sideFav.Click+=(_,_)=>NavigateCurrent("https://www.google.com");sideHistory.Click+=(_,_)=>NavigateCurrent("edge://history/");
        tabs.SelectedIndexChanged+=(_,_)=>SyncAddress();
    }

    private WebView2? Current()=>tabs.SelectedTab?.Tag as WebView2;
    private async Task AddTabAsync(string? url=null)
    {
        var page=new TabPage("Yeni sekme"){BackColor=dark};var web=new WebView2{Dock=DockStyle.Fill,DefaultBackgroundColor=dark};
        page.Tag=web;page.Controls.Add(web);tabs.TabPages.Add(page);tabs.SelectedTab=page;
        try
        {
            await web.EnsureCoreWebView2Async();
            web.CoreWebView2.Settings.IsStatusBarEnabled=false;
            web.CoreWebView2.Settings.AreDefaultContextMenusEnabled=true;
            web.CoreWebView2.Settings.AreDevToolsEnabled=true;
            web.CoreWebView2.NavigationStarting+=(_,e)=>{if(tabs.SelectedTab==page)address.Text=e.Uri;status.Text="Yükleniyor…";};
            web.CoreWebView2.NavigationCompleted+=(_,_)=>{if(tabs.SelectedTab==page)SyncAddress();status.Text="Hazır";};
            web.CoreWebView2.DocumentTitleChanged+=(_,_)=>{var t=web.CoreWebView2.DocumentTitle;page.Text=string.IsNullOrWhiteSpace(t)?"Sekme":t[..Math.Min(18,t.Length)];};
            if(url is null)web.NavigateToString(Dashboard);else web.Source=new Uri(url);
        }
        catch(Exception ex){status.Text="WebView2 başlatılamadı";MessageBox.Show("WebView2 Runtime başlatılamadı.\n\n"+ex.Message,"OYA Browser",MessageBoxButtons.OK,MessageBoxIcon.Error);}
    }
    private async Task NavigateAsync()
    {
        var s=address.Text.Trim();if(s.Length==0||Current()?.CoreWebView2 is null)return;
        if(Uri.TryCreate(s,UriKind.Absolute,out var u)&&(u.Scheme=="http"||u.Scheme=="https"))Current()!.CoreWebView2.Navigate(u.ToString());
        else if(!s.Contains(' ')&&s.Contains('.')&&Uri.TryCreate("https://"+s,UriKind.Absolute,out var site))Current()!.CoreWebView2.Navigate(site.ToString());
        else Current()!.CoreWebView2.Navigate("https://www.google.com/search?q="+Uri.EscapeDataString(s));
        await Task.CompletedTask;
    }
    private void NavigateCurrent(string url){if(Current()?.CoreWebView2 is not null)Current()!.CoreWebView2.Navigate(url);}
    private async Task GoHomeAsync(){if(Current() is{} w)w.NavigateToString(Dashboard);await Task.CompletedTask;}
    private void SyncAddress(){address.Text=Current()?.Source?.ToString()??"";}
    private void CloseTab(){if(tabs.SelectedTab is not{} p)return;(p.Tag as WebView2)?.Dispose();tabs.TabPages.Remove(p);if(tabs.TabPages.Count==0)_=AddTabAsync();}
}