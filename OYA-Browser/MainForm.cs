using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System.Drawing;
using System.Runtime.InteropServices;

namespace OYABrowser;

public sealed class MainForm : Form
{
    private readonly List<BrowserTab> browserTabs = new();
    private readonly List<(string Title,string Url)> bookmarks = new();
    private BrowserTab? activeTab;
    private readonly FlowLayoutPanel tabStrip = new();
    private readonly Panel topBar = new();
    private readonly Panel contentArea = new();
    private readonly TextBox address = new();
    private readonly Label status = new();
    private readonly Color dark = Color.FromArgb(18,18,22);
    private readonly Color bar = Color.FromArgb(27,27,33);
    private readonly Color surface = Color.FromArgb(43,43,51);
    private readonly Color red = Color.FromArgb(225,39,57);

    private const string Dashboard = """
<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OYA Browser</title>
<style>
*{box-sizing:border-box}:root{--red:#e84b5b;--glass:rgba(18,20,29,.76);--line:rgba(255,255,255,.18)}
body{margin:0;min-height:100vh;overflow-x:hidden;font-family:Segoe UI,Arial,sans-serif;color:#fff;background:#171722}
body:before{content:"";position:fixed;inset:0;z-index:-2;background:radial-gradient(ellipse at 50% 42%,rgba(218,112,112,.32),transparent 36%),radial-gradient(ellipse at 85% 20%,rgba(255,173,148,.28),transparent 30%),linear-gradient(180deg,#20202d 0%,#54404b 48%,#171722 100%)}
body:after{content:"";position:fixed;inset:0;z-index:-1;opacity:.42;background:linear-gradient(165deg,transparent 0 45%,rgba(8,9,16,.7) 46% 100%),repeating-linear-gradient(8deg,transparent 0 90px,rgba(255,255,255,.06) 91px 93px)}
::-webkit-scrollbar{width:9px;height:0}::-webkit-scrollbar-track{background:rgba(15,16,23,.55)}::-webkit-scrollbar-thumb{background:rgba(232,75,91,.55);border:2px solid rgba(15,16,23,.55);border-radius:99px}::-webkit-scrollbar-thumb:hover{background:rgba(240,100,115,.85)}
.top{height:62px;display:flex;align-items:center;gap:28px;padding:0 34px;background:rgba(8,9,15,.55);border-bottom:1px solid #ffffff22;backdrop-filter:blur(14px)}.brand{font-weight:900;letter-spacing:5px;text-shadow:0 0 18px #f45b69;font-size:21px}.nav{display:flex;gap:22px;font-size:13px;color:#e4dce2}.nav a{color:inherit;text-decoration:none}.nav a:hover{color:#ff8791}
.search-wrap{width:min(760px,92vw);margin:clamp(76px,13vh,145px) auto 44px;padding:8px;border-radius:18px;background:linear-gradient(120deg,rgba(232,75,91,.75),rgba(255,255,255,.22),rgba(232,75,91,.4));box-shadow:0 14px 38px #0005}.search{width:100%;height:58px;display:flex;flex-flow:row nowrap;align-items:center;gap:10px;background:rgba(17,18,27,.94);border:1px solid #ffffff30;border-radius:13px;padding:6px 8px 6px 20px;box-shadow:inset 0 1px 0 #ffffff12}.search input{display:block;flex:1 1 auto;width:0;min-width:0;height:100%;border:0;outline:0;background:transparent;color:#fff;padding:0 10px;font-size:16px}.search input::placeholder{color:#aaa8b4}.search button{flex:0 0 auto;white-space:nowrap;border:0;border-radius:10px;background:linear-gradient(135deg,#f06473,#c52e45);color:#fff;font-weight:750;padding:12px 25px;cursor:pointer;box-shadow:0 5px 14px #d33b5040}.search button:hover{filter:brightness(1.12)}
main{width:calc(100% - 64px);max-width:1600px;margin:0 auto 30px}.hero{display:grid;grid-template-columns:1.1fr .9fr;gap:18px}.panel{background:var(--glass);border:1px solid var(--line);border-radius:17px;backdrop-filter:blur(18px);box-shadow:0 15px 45px #0004}.welcome{padding:24px 27px;display:flex;flex-direction:column;justify-content:center;min-height:142px}.eyebrow{font-size:11px;letter-spacing:2px;color:#ff8b97;font-weight:800}.welcome h1{font-size:30px;margin:9px 0 5px}.welcome p{margin:0;color:#d3cbd2;font-size:13px}.clock{padding:20px 24px;display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:142px}.clockface{width:92px;height:92px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#555967,#11131b 72%);border:4px solid #ffffff25;box-shadow:0 8px 22px #0008;position:relative;flex:none}.hand{position:absolute;left:50%;bottom:50%;width:3px;border-radius:4px;background:#fff;transform-origin:bottom}.hour{height:25px;transform:translateX(-50%) rotate(35deg)}.minute{height:34px;transform:translateX(-50%) rotate(115deg)}.clocktext{text-align:right}.time{font-size:30px;font-weight:750}.date{font-size:13px;color:#d7d0d7;margin-top:5px}
.widgets{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-top:18px}.widget{padding:19px;min-height:142px}.widget h2{margin:0 0 13px;color:#ff8290;font-size:12px;letter-spacing:1.5px}.widget p{margin:0;color:#ded8df;font-size:13px;line-height:1.65}.topic{display:flex;justify-content:space-between;gap:8px;padding:7px 0;border-bottom:1px solid #ffffff17;font-size:12px;color:#eee}.topic:last-child{border:0}
.section{margin-top:18px;padding:19px 22px}.section-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:14px}.section h2{margin:0;color:#ff8290;font-size:12px;letter-spacing:1.7px}.apps{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}.app{display:flex;align-items:center;justify-content:center;flex-direction:column;gap:9px;min-height:86px;border-radius:13px;background:#ffffff12;border:1px solid #ffffff1c;text-decoration:none;color:#fff;font-size:12px;transition:.18s}.app:hover{transform:translateY(-3px);background:#e84b5b33;border-color:#ff8791}.icon{width:38px;height:38px;border-radius:12px;background:linear-gradient(145deg,#f16a77,#9e263e);display:grid;place-items:center;font-size:20px;font-weight:800;box-shadow:0 5px 15px #0004}
.dock{display:flex;justify-content:center;gap:12px;margin:18px auto 0;padding:12px;width:max-content;max-width:100%;flex-wrap:wrap}.dock a{width:43px;height:43px;border-radius:13px;background:#ffffff20;border:1px solid #ffffff25;display:grid;place-items:center;text-decoration:none;color:white;font-size:20px}.dock a:hover{background:#e84b5b}
@media(max-width:760px){.top{padding:0 18px;gap:12px}.nav{display:none}.search-wrap{margin:clamp(52px,9vh,90px) auto 28px;width:94vw}.search{height:54px;padding-left:12px}.search input{font-size:14px}.search button{padding:11px 16px}.hero{grid-template-columns:1fr}.widgets{grid-template-columns:1fr}.apps{grid-template-columns:repeat(3,1fr)}main{width:calc(100% - 28px);margin-top:12px}.welcome h1{font-size:25px}}
</style></head><body>
<header class="top"><div class="brand">OYA</div><nav class="nav"><a href="#" onclick="return false">Ana sayfa</a><a href="https://www.google.com">Keşfet</a><a href="https://www.youtube.com">Videolar</a><a href="https://github.com">Yer imleri</a></nav></header>
<main><div class="search-wrap"><form class="search" action="https://www.google.com/search" method="get"><input name="q" autofocus autocomplete="off" placeholder="Google'da veya web'de ara..."><button type="submit">ARA ↗</button></form></div><div class="hero"><section class="panel welcome"><div class="eyebrow">OYA BROWSER · KİŞİSEL BAŞLANGIÇ</div><h1>Güzel bir gün, yeni bir keşif.</h1><p>Aradığın her şey tek bir yerde. Hızlı erişimle devam et.</p></section><section class="panel clock"><div class="clockface"><i class="hand hour"></i><i class="hand minute"></i></div><div class="clocktext"><div class="time" id="clock">--:--:--</div><div class="date" id="date"></div></div></section></div>
<div class="widgets"><section class="panel widget"><h2>HIZLI KEŞİF</h2><div class="topic"><span>Google ile web'de ara</span><b>↗</b></div><div class="topic"><span>Güncel videoları keşfet</span><b>↗</b></div><div class="topic"><span>Açık kaynak projelere göz at</span><b>↗</b></div></section><section class="panel widget"><h2>OYA ASİSTAN</h2><p>OYA Browser ana sayfana hoş geldin. Sık kullandığın siteleri aşağıdan açabilir, üstteki arama alanından internette arama yapabilirsin.</p></section><section class="panel widget"><h2>BUGÜNÜN NOTU</h2><p>Yeni fikirler, yeni keşifler. Bu alanı ileride kişisel notların ve hatırlatıcıların için geliştireceğiz.</p></section></div>
<section class="panel section"><div class="section-head"><h2>UYGULAMALAR & HIZLI ERİŞİM</h2><span class="eyebrow">FAVORİLER</span></div><div class="apps"><a class="app" href="https://www.google.com"><span class="icon">G</span>Google</a><a class="app" href="https://www.youtube.com"><span class="icon">▶</span>YouTube</a><a class="app" href="https://github.com"><span class="icon">⌘</span>GitHub</a><a class="app" href="https://www.wikipedia.org"><span class="icon">W</span>Wikipedia</a><a class="app" href="https://www.roblox.com"><span class="icon">◇</span>Roblox</a><a class="app" href="https://www.twitch.tv"><span class="icon">▣</span>Twitch</a></div></section>
<div class="panel dock"><a href="https://www.google.com" title="Google">G</a><a href="https://www.youtube.com" title="YouTube">▶</a><a href="https://github.com" title="GitHub">⌘</a><a href="https://www.wikipedia.org" title="Wikipedia">W</a><a href="https://www.roblox.com" title="Roblox">◇</a></div></main>
<script>function update(){let d=new Date();document.getElementById('clock').textContent=d.toLocaleTimeString('tr-TR');document.getElementById('date').textContent=d.toLocaleDateString('tr-TR',{weekday:'long',day:'numeric',month:'long',year:'numeric'});}update();setInterval(update,1000);</script></body></html>
""";

    public MainForm()
    {
        Text = "OYA Browser";
        FormBorderStyle = FormBorderStyle.None;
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
            else if(e.Control && e.KeyCode==Keys.W){e.SuppressKeyPress=true;if(activeTab is not null)CloseTab(activeTab);}
            else if(e.Control && e.KeyCode==Keys.L){e.SuppressKeyPress=true;address.Focus();address.SelectAll();}
            else if(e.Control && e.KeyCode==Keys.R){e.SuppressKeyPress=true;Current()?.Reload();}
        };
    }

    private Button MakeButton(string text,int width=38)
    {
        var b=new Button{Text=text,Width=width,Height=32,Margin=new Padding(3),FlatStyle=FlatStyle.Flat,BackColor=surface,ForeColor=Color.White,Cursor=Cursors.Hand,Font=new Font("Segoe UI Symbol",12F,FontStyle.Regular),UseVisualStyleBackColor=false};
        b.FlatAppearance.BorderColor=Color.FromArgb(65,65,74);b.FlatAppearance.MouseOverBackColor=Color.FromArgb(78,34,42);return b;
    }

    private Button MakeToolbarIconButton(ToolbarIcon icon,int width)
        => new ToolbarIconButton(icon,width,surface);

    private void BuildLayout()
    {
        var root = new TableLayoutPanel { Dock=DockStyle.Fill, BackColor=dark, ColumnCount=2, RowCount=3, Margin=Padding.Empty, Padding=Padding.Empty };
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,54));
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute,40));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute,42));
        root.RowStyles.Add(new RowStyle(SizeType.Percent,100));

        var side = new FlowLayoutPanel { Dock=DockStyle.Fill, FlowDirection=FlowDirection.TopDown, WrapContents=false, BackColor=Color.FromArgb(22,22,27), Padding=new Padding(6,12,6,6), Margin=Padding.Empty };
        var sideHome=MakeButton("\uE80F",40); var sideFav=MakeButton("\uE734",40); var sideHistory=MakeButton("\uE81C",40);
        foreach(var iconButton in new[]{sideHome,sideFav,sideHistory}) iconButton.Font=new Font("Segoe MDL2 Assets",12F);
        side.Controls.AddRange(new Control[]{sideHome,sideFav,sideHistory});
        root.Controls.Add(side,0,0); root.SetRowSpan(side,3);

        topBar.Dock=DockStyle.Fill; topBar.BackColor=Color.FromArgb(21,21,26); topBar.Margin=Padding.Empty;
        tabStrip.Dock=DockStyle.Fill; tabStrip.BackColor=Color.FromArgb(21,21,26);
        tabStrip.FlowDirection=FlowDirection.LeftToRight; tabStrip.WrapContents=false; tabStrip.AutoScroll=false;
        tabStrip.SizeChanged+=(_,_)=>ResizeTabItems();
        tabStrip.Padding=new Padding(7,5,7,2); tabStrip.Margin=Padding.Empty;
        var newTabButton=MakeButton("\uE710",34); newTabButton.Font=new Font("Segoe MDL2 Assets",12F); newTabButton.Height=28; newTabButton.Margin=new Padding(3,0,3,0);
        newTabButton.Click+=async(_,_)=>await AddTabAsync();
        tabStrip.Controls.Add(newTabButton);
        var windowButtons=new FlowLayoutPanel { Dock=DockStyle.Right, Width=138, Height=40, FlowDirection=FlowDirection.LeftToRight,
            WrapContents=false, BackColor=Color.FromArgb(21,21,26), Padding=Padding.Empty, Margin=Padding.Empty };
        var minimize=MakeWindowButton("—");
        var maximize=MakeWindowButton("□");
        var close=MakeWindowButton("×");
        close.FlatAppearance.MouseOverBackColor=Color.FromArgb(196,43,55);
        windowButtons.Controls.AddRange(new Control[]{minimize,maximize,close});
        minimize.Click+=(_,_)=>WindowState=FormWindowState.Minimized;
        maximize.Click+=(_,_)=>ToggleMaximize();
        close.Click+=(_,_)=>Close();
        topBar.Controls.Add(tabStrip); topBar.Controls.Add(windowButtons);
        topBar.MouseDown+=TopBar_MouseDown; tabStrip.MouseDown+=TopBar_MouseDown;
        topBar.DoubleClick+=(_,_)=>ToggleMaximize();
        root.Controls.Add(topBar,1,0);

        var toolbar=new Panel { Dock=DockStyle.Fill, BackColor=bar, Padding=new Padding(7,4,7,4), Margin=Padding.Empty };
        var row=new TableLayoutPanel { Dock=DockStyle.Fill, ColumnCount=7, RowCount=1, BackColor=bar, Margin=Padding.Empty };
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,44));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,44));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,44));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,44));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,42));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,42));

        // Chrome-style navigation controls: icons, compact spacing and useful tooltips.
        var back=MakeToolbarIconButton(ToolbarIcon.Back,40);
        var forward=MakeToolbarIconButton(ToolbarIcon.Forward,40);
        var reload=MakeToolbarIconButton(ToolbarIcon.Reload,40);
        var home=MakeToolbarIconButton(ToolbarIcon.Home,40);
        var bookmark=MakeToolbarIconButton(ToolbarIcon.Bookmark,38);
        var menu=MakeToolbarIconButton(ToolbarIcon.Menu,38);
        var tips=new ToolTip();
        tips.SetToolTip(back,"Geri");
        tips.SetToolTip(forward,"İleri");
        tips.SetToolTip(reload,"Yenile");
        tips.SetToolTip(home,"Ana sayfa");
        tips.SetToolTip(bookmark,"Bu sayfayı yer imlerine ekle");
        tips.SetToolTip(menu,"Diğer seçenekler");

        var addressHost=new RoundedPanel { Dock=DockStyle.Fill, Margin=new Padding(5,2,5,2), BackColor=Color.FromArgb(32,33,36), CornerRadius=16, Padding=new Padding(10,0,8,0) };
        var addressInner=new TableLayoutPanel { Dock=DockStyle.Fill, ColumnCount=2, RowCount=1, BackColor=Color.Transparent, Margin=Padding.Empty, Padding=Padding.Empty };
        addressInner.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,28));
        addressInner.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        var addressIcon=new Label { Text="\uE72E", Dock=DockStyle.Fill, ForeColor=Color.FromArgb(189,193,198), Font=new Font("Segoe MDL2 Assets",10F), TextAlign=ContentAlignment.MiddleCenter, Margin=Padding.Empty };
        address.Dock=DockStyle.Fill; address.Margin=Padding.Empty; address.BackColor=Color.FromArgb(32,33,36);
        address.ForeColor=Color.White; address.BorderStyle=BorderStyle.None; address.Font=new Font("Segoe UI",9F);
        address.PlaceholderText="Google'da arayın veya URL yazın";
        addressInner.Controls.Add(addressIcon,0,0); addressInner.Controls.Add(address,1,0); addressHost.Controls.Add(addressInner);

        Control[] nav={back,forward,reload,home,addressHost,bookmark,menu};
        for(int i=0;i<nav.Length;i++){nav[i].Dock=DockStyle.Fill;nav[i].Margin=new Padding(3);row.Controls.Add(nav[i],i,0);}
        toolbar.Controls.Add(row); root.Controls.Add(toolbar,1,1);

        var menuItems=new ContextMenuStrip();
        menuItems.Items.Add("Yeni sekme",null,async(_,_)=>await AddTabAsync());
        menuItems.Items.Add("Geçmiş",null,(_,_)=>NavigateCurrent("edge://history/"));
        menuItems.Items.Add("İndirilenler",null,(_,_)=>NavigateCurrent("edge://downloads/"));
        menuItems.Items.Add("Ayarlar",null,(_,_)=>NavigateCurrent("edge://settings/"));
        menu.Click+=(_,_)=>menuItems.Show(menu, new Point(0,menu.Height));

        var bookmarkMenu=new ContextMenuStrip();
        bookmark.Click+=(_,_) =>
        {
            var current=Current()?.Source?.ToString();
            if(string.IsNullOrWhiteSpace(current))return;
            var title=Current()?.CoreWebView2?.DocumentTitle;
            if(!bookmarks.Any(x=>x.Url==current))
                bookmarks.Add((string.IsNullOrWhiteSpace(title)?current:title,current));
            bookmark.Text="\uE735";
            bookmarkMenu.Items.Clear();
            foreach(var item in bookmarks)
                bookmarkMenu.Items.Add(item.Title,null,(_,_)=>NavigateCurrent(item.Url));
            bookmarkMenu.Items.Add(new ToolStripSeparator());
            bookmarkMenu.Items.Add("Yer imlerini temizle",null,(_,_)=>{bookmarks.Clear();bookmark.Text="\uE734";});
            bookmarkMenu.Show(bookmark,new Point(0,bookmark.Height));
        };

        contentArea.Dock=DockStyle.Fill; contentArea.BackColor=dark; contentArea.Margin=Padding.Empty;
        root.Controls.Add(contentArea,1,2); Controls.Add(root);

        back.Click+=(_,_)=>{if(activeTab?.Web.CanGoBack==true)activeTab.Web.GoBack();};
        forward.Click+=(_,_)=>{if(activeTab?.Web.CanGoForward==true)activeTab.Web.GoForward();};
        reload.Click+=(_,_)=>activeTab?.Web.Reload(); home.Click+=async(_,_)=>await GoHomeAsync();
        address.KeyDown+=async(_,e)=>{if(e.KeyCode==Keys.Enter){e.SuppressKeyPress=true;await NavigateAsync();}};
        sideHome.Click+=async(_,_)=>await GoHomeAsync();
        sideFav.Click+=(_,_)=>bookmark.PerformClick();
        sideHistory.Click+=(_,_)=>NavigateCurrent("edge://history/");
    }

    private Button MakeWindowButton(string text)
    {
        var b=new Button { Text=text, Width=46, Height=40, Margin=Padding.Empty, Padding=Padding.Empty,
            FlatStyle=FlatStyle.Flat, BackColor=Color.FromArgb(21,21,26), ForeColor=Color.White,
            Font=new Font("Segoe UI",10F), Cursor=Cursors.Hand };
        b.FlatAppearance.BorderSize=0;
        b.FlatAppearance.MouseOverBackColor=Color.FromArgb(65,65,74);
        return b;
    }

    private void ToggleMaximize()
    {
        WindowState=WindowState==FormWindowState.Maximized?FormWindowState.Normal:FormWindowState.Maximized;
    }

    private void TopBar_MouseDown(object? sender,MouseEventArgs e)
    {
        if(e.Button!=MouseButtons.Left || WindowState==FormWindowState.Maximized)return;
        ReleaseCapture();
        SendMessage(Handle,0xA1,new IntPtr(2),IntPtr.Zero);
    }

    [DllImport("user32.dll")] private static extern bool ReleaseCapture();
    [DllImport("user32.dll")] private static extern IntPtr SendMessage(IntPtr hWnd,int msg,IntPtr wParam,IntPtr lParam);

    protected override void WndProc(ref Message m)
    {
        const int WM_NCHITTEST=0x84;
        const int HTLEFT=10, HTRIGHT=11, HTTOP=12, HTTOPLEFT=13, HTTOPRIGHT=14,
            HTBOTTOM=15, HTBOTTOMLEFT=16, HTBOTTOMRIGHT=17;
        if(m.Msg==WM_NCHITTEST && WindowState!=FormWindowState.Maximized)
        {
            base.WndProc(ref m);
            if((int)m.Result==0)
            {
                long p=m.LParam.ToInt64();
                int x=unchecked((short)(p&0xffff)), y=unchecked((short)((p>>16)&0xffff));
                var r=RectangleToScreen(ClientRectangle);
                const int grip=7;
                bool left=x<r.Left+grip, right=x>=r.Right-grip, top=y<r.Top+grip, bottom=y>=r.Bottom-grip;
                if(top&&left)m.Result=(IntPtr)HTTOPLEFT;
                else if(top&&right)m.Result=(IntPtr)HTTOPRIGHT;
                else if(bottom&&left)m.Result=(IntPtr)HTBOTTOMLEFT;
                else if(bottom&&right)m.Result=(IntPtr)HTBOTTOMRIGHT;
                else if(left)m.Result=(IntPtr)HTLEFT;
                else if(right)m.Result=(IntPtr)HTRIGHT;
                else if(top)m.Result=(IntPtr)HTTOP;
                else if(bottom)m.Result=(IntPtr)HTBOTTOM;
            }
            return;
        }
        base.WndProc(ref m);
    }

    private Button MakeTabButton(string title)
    {
        var b=new Button { Text=title, Width=190, Height=28, Margin=Padding.Empty, FlatStyle=FlatStyle.Flat,
            BackColor=surface, ForeColor=Color.White, TextAlign=ContentAlignment.MiddleLeft,
            Padding=new Padding(9,0,4,0), Cursor=Cursors.Hand };
        b.FlatAppearance.BorderColor=Color.FromArgb(65,65,74);
        b.FlatAppearance.MouseOverBackColor=Color.FromArgb(78,34,42);
        return b;
    }

    private void SelectTab(BrowserTab tab)
    {
        if(!browserTabs.Contains(tab)) return;
        activeTab=tab; contentArea.SuspendLayout(); contentArea.Controls.Clear();
        tab.Web.Dock=DockStyle.Fill; contentArea.Controls.Add(tab.Web); contentArea.ResumeLayout();
        foreach(var item in browserTabs)
        {
            item.TabButton.BackColor=item==tab?Color.FromArgb(48,35,41):surface;
            item.TabButton.FlatAppearance.BorderColor=item==tab?red:Color.FromArgb(65,65,74);
        }
        SyncAddress();
    }

    private void ResizeTabItems()
    {
        if(tabStrip.ClientSize.Width<=0 || browserTabs.Count==0)return;
        int available=Math.Max(0,tabStrip.ClientSize.Width-18);
        int width=Math.Clamp(available/browserTabs.Count,76,224);
        foreach(var tab in browserTabs)
        {
            tab.Holder.Width=width;
            tab.TabButton.Width=Math.Max(48,width-30);
            if(tab.Holder.Controls.Count>1)
            {
                var close=tab.Holder.Controls[1];
                close.Width=26; close.Location=new Point(width-26,0);
            }
        }
    }

    private WebView2? Current()=>activeTab?.Web;

    private async Task AddTabAsync(string? url=null)
    {
        var web=new WebView2 { Dock=DockStyle.Fill, DefaultBackgroundColor=dark };
        var tabButton=MakeTabButton("Yeni sekme");
        var closeButton=MakeButton("\uE8BB",28); closeButton.Font=new Font("Segoe MDL2 Assets",9F); closeButton.Height=27;
        var holder=new Panel { Width=224, Height=30, Margin=new Padding(2,0,2,0), BackColor=Color.Transparent };
        tabButton.Location=new Point(0,0); closeButton.Location=new Point(192,0); closeButton.Width=28;
        holder.Controls.Add(tabButton); holder.Controls.Add(closeButton);
        var tab=new BrowserTab(web,tabButton,holder); browserTabs.Add(tab); tabStrip.Controls.Add(holder); var newTabButton=tabStrip.Controls.Cast<Control>().FirstOrDefault(c=>c is Button b && b.Text=="+"); if(newTabButton is not null)tabStrip.Controls.SetChildIndex(newTabButton,tabStrip.Controls.Count-1); ResizeTabItems();
        tabButton.Click+=(_,_)=>SelectTab(tab); closeButton.Click+=(_,_)=>CloseTab(tab);
        SelectTab(tab);
        try
        {
            await web.EnsureCoreWebView2Async();
            web.CoreWebView2.Settings.IsStatusBarEnabled=false;
            web.CoreWebView2.Settings.AreDefaultContextMenusEnabled=true;
            web.CoreWebView2.Settings.AreDevToolsEnabled=true;
            web.CoreWebView2.NavigationStarting+=(_,ev)=>{if(activeTab==tab)address.Text=ev.Uri;status.Text="Yükleniyor…";};
            web.CoreWebView2.NavigationCompleted+=(_,_)=>{if(activeTab==tab)SyncAddress();status.Text="Hazır";};
            web.CoreWebView2.DocumentTitleChanged+=(_,_)=>{
                var t=web.CoreWebView2.DocumentTitle;
                tabButton.Text=string.IsNullOrWhiteSpace(t)?"Sekme":t[..Math.Min(18,t.Length)];
            };
            if(url is null)web.NavigateToString(Dashboard);else web.Source=new Uri(url);
        }
        catch(Exception ex)
        {
            status.Text="WebView2 başlatılamadı";
            MessageBox.Show("WebView2 Runtime başlatılamadı.\n\n"+ex.Message,"OYA Browser",MessageBoxButtons.OK,MessageBoxIcon.Error);
        }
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
    private void CloseTab(BrowserTab tab)
    {
        int index=browserTabs.IndexOf(tab); if(index<0)return;
        bool wasActive=activeTab==tab; browserTabs.Remove(tab); tabStrip.Controls.Remove(tab.Holder);
        tab.Web.Dispose(); tab.Holder.Dispose();
        if(wasActive)
        {
            if(browserTabs.Count>0)SelectTab(browserTabs[Math.Min(index,browserTabs.Count-1)]);
            else{activeTab=null;contentArea.Controls.Clear();_=AddTabAsync();}
        }
    }

    private sealed class BrowserTab
    {
        public WebView2 Web { get; }
        public Button TabButton { get; }
        public Panel Holder { get; }
        public BrowserTab(WebView2 web,Button tabButton,Panel holder){Web=web;TabButton=tabButton;Holder=holder;}
    }
}

internal sealed class RoundedPanel : Panel
{
    public int CornerRadius { get; set; } = 14;

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
        using var path = new System.Drawing.Drawing2D.GraphicsPath();
        int d = CornerRadius * 2;
        path.AddArc(0, 0, d, d, 180, 90);
        path.AddArc(Width - d - 1, 0, d, d, 270, 90);
        path.AddArc(Width - d - 1, Height - d - 1, d, d, 0, 90);
        path.AddArc(0, Height - d - 1, d, d, 90, 90);
        path.CloseFigure();
        Region = new Region(path);
    }
}

internal enum ToolbarIcon { Back, Forward, Reload, Home, Bookmark, Menu }

internal sealed class ToolbarIconButton : Button
{
    private readonly ToolbarIcon icon;

    public ToolbarIconButton(ToolbarIcon icon,int width,Color background)
    {
        this.icon=icon;
        Text=string.Empty;
        Width=width;
        Height=32;
        Margin=new Padding(3);
        FlatStyle=FlatStyle.Flat;
        BackColor=background;
        ForeColor=Color.FromArgb(232,234,237);
        Cursor=Cursors.Hand;
        UseVisualStyleBackColor=false;
        FlatAppearance.BorderColor=Color.FromArgb(65,65,74);
        FlatAppearance.MouseOverBackColor=Color.FromArgb(78,34,42);
        SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.ResizeRedraw,true);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaintBackground(e);
        var g=e.Graphics;
        g.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
        float x=ClientSize.Width/2f, y=ClientSize.Height/2f;
        using var pen=new Pen(ForeColor,2.0f);
        pen.StartCap=System.Drawing.Drawing2D.LineCap.Round;
        pen.EndCap=System.Drawing.Drawing2D.LineCap.Round;
        pen.LineJoin=System.Drawing.Drawing2D.LineJoin.Round;

        switch(icon)
        {
            case ToolbarIcon.Back:
                g.DrawLine(pen,x+6,y,x-6,y);
                g.DrawLine(pen,x-6,y,x,y-6);
                g.DrawLine(pen,x-6,y,x,y+6);
                break;
            case ToolbarIcon.Forward:
                g.DrawLine(pen,x-6,y,x+6,y);
                g.DrawLine(pen,x+6,y,x,y-6);
                g.DrawLine(pen,x+6,y,x,y+6);
                break;
            case ToolbarIcon.Reload:
                g.DrawArc(pen,x-7,y-7,14,14,42,285);
                g.DrawLine(pen,x+6,y-7,x+7,y-1);
                g.DrawLine(pen,x+6,y-7,x,y-6);
                break;
            case ToolbarIcon.Home:
                g.DrawLine(pen,x-8,y-1,x,y-8);
                g.DrawLine(pen,x,y-8,x+8,y-1);
                g.DrawLine(pen,x-6,y-3,x-6,y+8);
                g.DrawLine(pen,x+6,y-3,x+6,y+8);
                g.DrawLine(pen,x-6,y+8,x+6,y+8);
                g.DrawLine(pen,x-2,y+8,x-2,y+2);
                g.DrawLine(pen,x+2,y+8,x+2,y+2);
                break;
            case ToolbarIcon.Bookmark:
                g.DrawLine(pen,x-6,y-8,x+6,y-8);
                g.DrawLine(pen,x-6,y-8,x-6,y+8);
                g.DrawLine(pen,x+6,y-8,x+6,y+8);
                g.DrawLine(pen,x-6,y+8,x,y+3);
                g.DrawLine(pen,x+6,y+8,x,y+3);
                break;
            case ToolbarIcon.Menu:
                using(var brush=new SolidBrush(ForeColor))
                {
                    g.FillEllipse(brush,x-8,y-1.7f,3.4f,3.4f);
                    g.FillEllipse(brush,x-1.7f,y-1.7f,3.4f,3.4f);
                    g.FillEllipse(brush,x+4.6f,y-1.7f,3.4f,3.4f);
                }
                break;
        }
    }
}
