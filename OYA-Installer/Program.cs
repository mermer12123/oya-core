using System.Diagnostics;
using System.IO.Compression;
using System.Reflection;

namespace OYAInstaller;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        ApplicationConfiguration.Initialize();
        Application.Run(new SetupForm());
    }
}

internal sealed class SetupForm : Form
{
    private readonly Panel content = new();
    private readonly Label title = new();
    private readonly Label subtitle = new();
    private readonly TextBox folder = new();
    private readonly CheckBox desktop = new();
    private readonly CheckBox startMenu = new();
    private readonly ProgressBar progress = new();
    private readonly Label status = new();
    private readonly Button back = new();
    private readonly Button next = new();
    private readonly Button cancel = new();
    private readonly CheckBox launch = new();
    private int page;
    private string installPath = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "OYA Browser");

    public SetupForm()
    {
        Text = "OYA Browser Kurulumu";
        ClientSize = new Size(780, 520);
        MinimumSize = MaximumSize = Size;
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        BackColor = Color.White;
        Font = new Font("Segoe UI", 9.5f);
        try { Icon = new Icon(Assembly.GetExecutingAssembly().GetManifestResourceStream("OYAInstaller.SetupIcon.ico")!); } catch { }

        var top = new Panel { Dock = DockStyle.Top, Height = 94, BackColor = Color.White };
        var logo = new PictureBox { Left = 28, Top = 18, Width = 58, Height = 58, SizeMode = PictureBoxSizeMode.Zoom };
        try { logo.Image = Icon.ExtractAssociatedIcon(Application.ExecutablePath)?.ToBitmap(); } catch { }
        top.Controls.Add(logo);
        var brand = new Label { Text = "OYA Browser", Left = 102, Top = 23, AutoSize = true, Font = new Font("Segoe UI Semibold", 19, FontStyle.Bold), ForeColor = Color.FromArgb(35, 45, 62) };
        top.Controls.Add(brand);
        var tagline = new Label { Text = "Kurulum sihirbazı", Left = 104, Top = 57, AutoSize = true, ForeColor = Color.FromArgb(115, 125, 140) };
        top.Controls.Add(tagline);
        Controls.Add(top);
        Controls.Add(new Panel { Dock = DockStyle.Top, Height = 1, BackColor = Color.FromArgb(232, 236, 242) });

        content.Dock = DockStyle.Fill;
        content.Padding = new Padding(42, 28, 42, 18);
        Controls.Add(content);

        var footer = new Panel { Dock = DockStyle.Bottom, Height = 76, BackColor = Color.FromArgb(249, 250, 252) };
        footer.Controls.Add(new Panel { Dock = DockStyle.Top, Height = 1, BackColor = Color.FromArgb(232, 236, 242) });
        cancel.Text = "İptal"; cancel.SetBounds(500, 21, 82, 36); StyleButton(cancel, false); cancel.Click += (_, _) => Close();
        back.Text = "Geri"; back.SetBounds(590, 21, 76, 36); StyleButton(back, false); back.Click += (_, _) => { if (page > 0) { page--; RenderPage(); } };
        next.Text = "İleri"; next.SetBounds(674, 21, 82, 36); StyleButton(next, true); next.Click += async (_, _) => await NextAsync();
        footer.Controls.AddRange(new Control[] { cancel, back, next });
        Controls.Add(footer);
        RenderPage();
    }

    private static void StyleButton(Button b, bool primary)
    {
        b.FlatStyle = FlatStyle.Flat;
        b.FlatAppearance.BorderSize = primary ? 0 : 1;
        b.FlatAppearance.BorderColor = Color.FromArgb(210, 218, 228);
        b.BackColor = primary ? Color.FromArgb(35, 111, 230) : Color.White;
        b.ForeColor = primary ? Color.White : Color.FromArgb(45, 55, 70);
        b.Font = new Font("Segoe UI Semibold", 9.5f, FontStyle.Bold);
        b.Cursor = Cursors.Hand;
    }

    private void Heading(string heading, string description)
    {
        content.Controls.Clear();
        title.Text = heading; title.SetBounds(42, 26, 660, 42);
        title.Font = new Font("Segoe UI Semibold", 21, FontStyle.Bold);
        title.ForeColor = Color.FromArgb(32, 43, 60);
        subtitle.Text = description; subtitle.SetBounds(44, 76, 650, 48);
        subtitle.ForeColor = Color.FromArgb(105, 116, 132);
        subtitle.Font = new Font("Segoe UI", 10.5f);
        content.Controls.Add(title); content.Controls.Add(subtitle);
    }

    private void RenderPage()
    {
        back.Visible = page > 0 && page < 3;
        next.Enabled = true;
        if (page == 0)
        {
            Heading("OYA Browser'a hoş geldiniz", "Daha sade ve akıcı bir gezinme deneyimi için OYA Browser'ı bilgisayarınıza kuralım.");
            var card = new Panel { Left = 44, Top = 148, Width = 650, Height = 190, BackColor = Color.FromArgb(246, 249, 255) };
            var big = new Label { Text = "Hazırsanız başlayalım.", Left = 28, Top = 32, AutoSize = true, Font = new Font("Segoe UI Semibold", 16, FontStyle.Bold), ForeColor = Color.FromArgb(38, 57, 85) };
            var desc = new Label { Text = "Kurulum birkaç dakika sürebilir. OYA Browser dosyaları bilgisayarınıza kopyalanacak ve gerekli bileşenler kontrol edilecek.", Left = 30, Top = 82, Width = 570, Height = 70, ForeColor = Color.FromArgb(85, 101, 122) };
            card.Controls.Add(big); card.Controls.Add(desc); content.Controls.Add(card);
            next.Text = "Başlayalım";
        }
        else if (page == 1)
        {
            Heading("Kurulum konumu", "OYA Browser'ın yükleneceği klasörü seçin. İsterseniz varsayılan konumu kullanabilirsiniz.");
            folder.SetBounds(44, 158, 520, 34); folder.Text = installPath;
            var browse = new Button { Text = "Gözat...", Left = 574, Top = 157, Width = 118, Height = 36 }; StyleButton(browse, false);
            browse.Click += (_, _) => { using var d = new FolderBrowserDialog { SelectedPath = folder.Text, Description = "Kurulum klasörünü seçin" }; if (d.ShowDialog(this) == DialogResult.OK) folder.Text = d.SelectedPath; };
            desktop.Text = "Masaüstünde kısayol oluştur"; desktop.Checked = true; desktop.SetBounds(46, 224, 330, 28);
            startMenu.Text = "Başlat menüsünde kısayol oluştur"; startMenu.Checked = true; startMenu.SetBounds(46, 260, 360, 28);
            content.Controls.AddRange(new Control[] { folder, browse, desktop, startMenu });
            next.Text = "Yükle";
        }
        else if (page == 2)
        {
            Heading("OYA Browser yükleniyor", "Lütfen kurulum tamamlanana kadar bu pencereyi açık tutun.");
            progress.SetBounds(44, 170, 650, 14); progress.Style = ProgressBarStyle.Marquee; progress.MarqueeAnimationSpeed = 24;
            status.Text = "Kurulum hazırlanıyor..."; status.SetBounds(44, 198, 650, 30); status.ForeColor = Color.FromArgb(90, 104, 122);
            content.Controls.Add(progress); content.Controls.Add(status);
            next.Visible = false; back.Visible = false; cancel.Enabled = false;
        }
        else
        {
            Heading("Kurulum tamamlandı", "OYA Browser bilgisayarınıza başarıyla yüklendi. Artık yeni tarayıcınızı kullanabilirsiniz.");
            launch.Text = "OYA Browser'ı şimdi başlat"; launch.Checked = true; launch.SetBounds(46, 190, 360, 30);
            content.Controls.Add(launch);
            next.Text = "Bitir"; next.Visible = true; back.Visible = false; cancel.Visible = false;
        }
    }

    private async Task NextAsync()
    {
        if (page == 0) { page = 1; RenderPage(); return; }
        if (page == 1)
        {
            installPath = folder.Text.Trim();
            if (string.IsNullOrWhiteSpace(installPath)) { MessageBox.Show(this, "Lütfen kurulum klasörünü seçin.", "OYA Browser", MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
            page = 2; RenderPage();
            var makeDesktop = desktop.Checked;
            var makeStartMenu = startMenu.Checked;
            try { await Task.Run(() => Install(makeDesktop, makeStartMenu)); }
            catch (Exception ex) { MessageBox.Show(this, "Kurulum tamamlanamadı:\\n" + ex.Message, "OYA Browser", MessageBoxButtons.OK, MessageBoxIcon.Error); page = 1; RenderPage(); return; }
            page = 3; RenderPage();
            return;
        }
        if (page == 3)
        {
            if (launch.Checked) try { Process.Start(new ProcessStartInfo(Path.Combine(installPath, "OYA Browser.exe")) { UseShellExecute = true }); } catch { }
            Close();
        }
    }

    private void Install(bool makeDesktop, bool makeStartMenu)
    {
        Directory.CreateDirectory(installPath);
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("OYAInstaller.BrowserPayload.zip")!)
        using (var archive = new ZipArchive(stream, ZipArchiveMode.Read))
            archive.ExtractToDirectory(installPath, true);

        var runtime = Path.Combine(Path.GetTempPath(), "OYA-WebView2-Setup.exe");
        using (var input = Assembly.GetExecutingAssembly().GetManifestResourceStream("OYAInstaller.WebView2Setup.exe")!)
        using (var output = File.Create(runtime)) input.CopyTo(output);
        try { Process.Start(new ProcessStartInfo(runtime, "/silent /install") { UseShellExecute = true, Verb = "runas" })?.WaitForExit(); } catch { }

        var exe = Path.Combine(installPath, "OYA Browser.exe");
        if (makeDesktop)
        {
            var desktopPath = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            CreateShortcut(Path.Combine(desktopPath, "OYA Browser.lnk"), exe);
        }
        if (makeStartMenu)
        {
            var menu = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.StartMenu), "Programs", "OYA Browser");
            Directory.CreateDirectory(menu);
            CreateShortcut(Path.Combine(menu, "OYA Browser.lnk"), exe);
        }
    }

    private static void CreateShortcut(string path, string target)
    {
        var type = Type.GetTypeFromProgID("WScript.Shell");
        dynamic shell = Activator.CreateInstance(type!)!;
        dynamic shortcut = shell.CreateShortcut(path);
        shortcut.TargetPath = target;
        shortcut.WorkingDirectory = Path.GetDirectoryName(target);
        shortcut.IconLocation = target + ",0";
        shortcut.Save();
    }
}
