package com.yusuf.afterglow.remote;

import android.app.*;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import androidx.browser.customtabs.CustomTabsIntent;
import androidx.browser.customtabs.CustomTabsClient;
import androidx.core.content.FileProvider;
import android.os.*;
import android.content.*;
import android.net.*;
import android.view.*;
import android.widget.*;
import android.webkit.*;
import java.net.*;
import java.util.concurrent.*;
import java.util.regex.*;
import java.io.*;
import org.json.JSONArray;
import org.json.JSONObject;

public class Main extends Activity {
    private static final String GITHUB_LATEST = "https://api.github.com/repos/YusufAkatt/AfterGlow-LG/releases/latest";
    private WebView web;
    private TextView title;
    private String host, share;
    private int generation;
    private boolean webLoaded, updateChecked;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final int bg = 0xff151020;

    public void onCreate(Bundle state) {
        super.onCreate(state);
        host = getPreferences(0).getString("host","192.168.1.127");
        share = extractShare(getIntent());
        if (Intent.ACTION_SEND.equals(getIntent().getAction()) && share == null) {
            toast("Paylaşımda video bağlantısı bulunamadı");
            finish();
            return;
        }
        LinearLayout root = new LinearLayout(this), bar = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(bg);
        title = new TextView(this);
        title.setTextColor(0xffffb35c);
        title.setTextSize(16);
        title.setPadding(32,0,0,0);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        Button youtube = new Button(this);
        youtube.setText("YouTube");
        youtube.setAllCaps(false);
        youtube.setOnClickListener(v -> youtube());
        bar.addView(youtube);
        Button settings = new Button(this);
        settings.setText("Bağlantı");
        settings.setOnClickListener(v -> settings());
        bar.addView(settings);
        root.addView(bar);
        web = new WebView(this);
        web.setBackgroundColor(bg);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.setWebViewClient(new WebViewClient() {
            public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest r) {
                return !r.getUrl().toString().startsWith(base(host));
            }
            public void onReceivedError(WebView w, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) title.setText("Hub bağlantısı kesildi");
            }
        });
        root.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        connect();
        if (share == null && state == null && Intent.ACTION_MAIN.equals(getIntent().getAction())) youtube();
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        String url = extractShare(intent);
        if (url != null) {
            share = url;
            connect();
        }
    }

    private String extractShare(Intent intent) {
        if (intent == null || !Intent.ACTION_SEND.equals(intent.getAction())) return null;
        String text = intent.getStringExtra(Intent.EXTRA_TEXT);
        Matcher m = Pattern.compile("https?://[^\\s<>]+").matcher(text == null ? "" : text);
        return m.find() ? m.group() : null;
    }

    private void youtube() {
        Uri home = Uri.parse("https://m.youtube.com/");
        String browser = CustomTabsClient.getPackageName(this, java.util.Arrays.asList("com.android.chrome", "org.mozilla.firefox", "com.microsoft.emmx", "com.sec.android.app.sbrowser"));
        if (browser != null) {
            Intent send = new Intent(this, SendVideo.class);
            int flags = PendingIntent.FLAG_UPDATE_CURRENT;
            if (Build.VERSION.SDK_INT >= 31) flags |= PendingIntent.FLAG_MUTABLE;
            PendingIntent cast = PendingIntent.getActivity(this, 7, send, flags);
            Bitmap icon = Bitmap.createBitmap(72,72,Bitmap.Config.ARGB_8888);
            Canvas canvas = new Canvas(icon);
            Paint pen = new Paint(Paint.ANTI_ALIAS_FLAG);
            pen.setColor(0xffffffff);
            pen.setStrokeWidth(5);
            pen.setStyle(Paint.Style.STROKE);
            canvas.drawRoundRect(5,12,67,54,5,5,pen);
            canvas.drawLine(22,62,50,62,pen);
            RemoteViews bottomBar = new RemoteViews(getPackageName(), R.layout.cast_bar);
            CustomTabsIntent tab = new CustomTabsIntent.Builder()
                    .setShowTitle(true)
                    .setUrlBarHidingEnabled(false)
                    .setActionButton(icon,"TV’de aç",cast,true)
                    .setSecondaryToolbarViews(bottomBar, new int[]{R.id.cast_btn}, cast)
                    .addMenuItem("AfterGlow ile TV’de aç",cast)
                    .setShareState(CustomTabsIntent.SHARE_STATE_ON).build();
            tab.intent.setPackage(browser);
            try { tab.launchUrl(this,home); return; } catch (ActivityNotFoundException ignored) {}
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW,home));
            toast("Video için Paylaş → AfterGlow Kumanda");
        } catch(ActivityNotFoundException e) { toast("YouTube veya tarayıcı bulunamadı"); }
    }
    private String base(String ip) { return "http://"+ip+":8787/"; }
    private void toast(String s) { Toast.makeText(this,s,Toast.LENGTH_LONG).show(); }
    private boolean local(String ip) {
        if (!ip.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}")) return false;
        for (String n: ip.split("\\.")) if (Integer.parseInt(n)>255 || (n.length()>1 && n.startsWith("0"))) return false;
        return ip.startsWith("192.168.") || ip.startsWith("10.") || ip.matches("172\\.(1[6-9]|2[0-9]|3[01])\\..*");
    }
    private String readText(String urlStr, int timeout) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection)new URL(urlStr).openConnection();
            c.setConnectTimeout(timeout);
            c.setReadTimeout(timeout);
            c.setUseCaches(false);
            c.setRequestProperty("User-Agent", "AfterGlow-Kumanda/" + BuildConfig.VERSION_NAME);
            if (c.getResponseCode() != 200) return null;
            try (InputStream in = c.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] b = new byte[4096];
                int k;
                while ((k = in.read(b)) > 0 && out.size() < 262144) out.write(b, 0, k);
                return out.toString("UTF-8");
            }
        } catch (Exception e) { return null; }
        finally { if (c != null) c.disconnect(); }
    }
    private boolean request(String ip, String path, int timeout) {
        if (!local(ip)) return false;
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection)new URL(base(ip)+path).openConnection();
            c.setConnectTimeout(timeout);
            c.setReadTimeout(timeout);
            c.setInstanceFollowRedirects(false);
            c.setUseCaches(false);
            if (c.getResponseCode()!=200) return false;
            if (!path.equals("api/ping")) return true;
            try (InputStream in = c.getInputStream()) {
                byte[] b = new byte[1024];
                int n=0,k;
                while (n<b.length && (k=in.read(b,n,b.length-n))>0) n+=k;
                return "afterglow-hub".equals(new JSONObject(new String(b,0,n,"UTF-8")).optString("name"));
            }
        } catch(Exception e) { return false; }
        finally { if (c!=null) c.disconnect(); }
    }
    private void connect() {
        int id = ++generation;
        String ip = host;
        String pendingShare = share;
        share = null;
        title.setText(pendingShare==null ? "Bağlanıyor…" : "TV’ye gönderiliyor…");
        if (!webLoaded) { webLoaded = true; web.loadUrl(base(ip)); }
        worker.submit(() -> {
            boolean found = request(ip,"api/ping",2200);
            boolean sent = found && (pendingShare==null || request(ip,"open?url="+Uri.encode(pendingShare),60000));
            runOnUiThread(() -> {
                if (id!=generation || isFinishing()) return;
                if (!sent) {
                    title.setText(found ? "Video açılamadı" : "Hub bulunamadı");
                    if (!found) settings();
                    else toast("Video TV’ye gönderilemedi");
                } else {
                    title.setText("Kumanda");
                    if (pendingShare!=null) toast("TV’de açılıyor");
                    if (!base(ip).equals(web.getUrl())) web.loadUrl(base(ip));
                    if (!updateChecked) { updateChecked = true; checkUpdate(false); }
                }
            });
        });
    }
    private static boolean newerVersion(String remote, String local) {
        if (remote == null || local == null) return false;
        String[] a = remote.replaceAll("[^0-9.]", "").split("\\.");
        String[] b = local.replaceAll("[^0-9.]", "").split("\\.");
        int len = Math.max(a.length, b.length);
        for (int i = 0; i < len; i++) {
            int x = i < a.length && !a[i].isEmpty() ? Integer.parseInt(a[i]) : 0;
            int y = i < b.length && !b[i].isEmpty() ? Integer.parseInt(b[i]) : 0;
            if (x != y) return x > y;
        }
        return false;
    }
    private void checkUpdate(boolean manual) {
        String ip = host;
        if (manual) toast("Güncelleme kontrol ediliyor…");
        worker.submit(() -> {
            String apkUrl = null, label = null, source = null;
            if (local(ip)) {
                String raw = readText(base(ip) + "api/apk", 2500);
                if (raw != null) {
                    try {
                        JSONObject j = new JSONObject(raw);
                        int vc = j.optInt("versionCode", 0);
                        String vn = j.optString("versionName", "");
                        if (vc > BuildConfig.VERSION_CODE) {
                            apkUrl = base(ip) + j.optString("url", "/apk/AfterGlow-Kumanda.apk").replaceFirst("^/", "");
                            label = vn.isEmpty() ? ("sürüm " + vc) : ("v" + vn);
                            source = "PC Hub (Wi-Fi)";
                        }
                    } catch (Exception ignored) {}
                }
            }
            if (apkUrl == null) {
                String gh = readText(GITHUB_LATEST, 4000);
                if (gh != null) {
                    try {
                        JSONObject j = new JSONObject(gh);
                        String tag = j.optString("tag_name", "");
                        if (newerVersion(tag, BuildConfig.VERSION_NAME)) {
                            JSONArray assets = j.optJSONArray("assets");
                            if (assets != null) {
                                for (int i = 0; i < assets.length(); i++) {
                                    JSONObject a = assets.getJSONObject(i);
                                    String dl = a.optString("browser_download_url", "");
                                    if (dl.endsWith(".apk")) { apkUrl = dl; label = tag; source = "GitHub"; break; }
                                }
                            }
                        }
                    } catch (Exception ignored) {}
                }
            }
            final String dlUrl = apkUrl, verLabel = label, srcName = source;
            runOnUiThread(() -> {
                if (isFinishing()) return;
                if (dlUrl == null) {
                    if (manual) toast("Uygulama güncel (v" + BuildConfig.VERSION_NAME + ")");
                    return;
                }
                new AlertDialog.Builder(this)
                    .setTitle("Güncelleme hazır (" + verLabel + ")")
                    .setMessage("Kaynak: " + srcName + "\nİndirip kurulsun mu?")
                    .setPositiveButton("Güncelle", (d, w) -> downloadAndInstall(dlUrl))
                    .setNegativeButton("Sonra", null)
                    .show();
            });
        });
    }
    private void downloadAndInstall(String urlStr) {
        toast("Güncelleme indiriliyor…");
        worker.submit(() -> {
            File out = new File(getCacheDir(), "update.apk");
            HttpURLConnection c = null;
            boolean ok = false;
            try {
                c = (HttpURLConnection)new URL(urlStr).openConnection();
                c.setConnectTimeout(8000);
                c.setReadTimeout(30000);
                c.setInstanceFollowRedirects(true);
                if (c.getResponseCode() == 200) {
                    try (InputStream in = c.getInputStream(); FileOutputStream fos = new FileOutputStream(out)) {
                        byte[] b = new byte[8192];
                        int k;
                        while ((k = in.read(b)) > 0) fos.write(b, 0, k);
                    }
                    ok = out.length() > 10000;
                }
            } catch (Exception ignored) {}
            finally { if (c != null) c.disconnect(); }
            boolean success = ok;
            runOnUiThread(() -> {
                if (!success) { toast("Güncelleme indirilemedi"); return; }
                Uri uri = FileProvider.getUriForFile(this, BuildConfig.APPLICATION_ID + ".files", out);
                Intent i = new Intent(Intent.ACTION_VIEW)
                    .setDataAndType(uri, "application/vnd.android.package-archive")
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                try { startActivity(i); }
                catch (Exception e) { toast("Kurulum ekranı açılamadı"); }
            });
        });
    }
    private void settings() {
        EditText input = new EditText(this);
        input.setSingleLine();
        input.setText(host);
        AlertDialog d = new AlertDialog.Builder(this).setTitle("Hub adresi (v" + BuildConfig.VERSION_NAME + ")")
            .setMessage("Aynı Wi-Fi ağına bağlan. Hub’ın yerel IPv4 adresini gir veya ağda ara.")
            .setView(input).setPositiveButton("Bağlan",null).setNegativeButton("Güncelle",null)
            .setNeutralButton("Ağda ara",null).show();
        d.getButton(-1).setOnClickListener(v -> {
            String ip = input.getText().toString().trim();
            if (!local(ip)) { input.setError("Yerel IPv4 adresi gir"); return; }
            host=ip;
            webLoaded = false;
            getPreferences(0).edit().putString("host",host).apply();
            d.dismiss();
            connect();
        });
        d.getButton(-2).setOnClickListener(v -> { d.dismiss(); checkUpdate(true); });
        d.getButton(-3).setOnClickListener(v -> {
            ConnectivityManager cm = getSystemService(ConnectivityManager.class);
            Network n = cm.getActiveNetwork();
            NetworkCapabilities caps = cm.getNetworkCapabilities(n);
            LinkProperties lp = cm.getLinkProperties(n);
            if (lp!=null && caps!=null && caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) {
                for (LinkAddress a:lp.getLinkAddresses()) {
                    String ip = a.getAddress().getHostAddress();
                    if (!local(ip) || a.getPrefixLength()>24) continue;
                    v.setEnabled(false);
                    d.setMessage("Yerel ağda AfterGlow aranıyor…");
                    String prefix=ip.substring(0,ip.lastIndexOf('.')+1);
                    worker.submit(() -> discover(prefix,input,d));
                    return;
                }
            }
            d.setMessage("Uygun Wi-Fi ağı bulunamadı. Adresi elle gir.");
        });
    }
    private void discover(String prefix, EditText input, AlertDialog d) {
        ExecutorService pool=Executors.newFixedThreadPool(12);
        String result=null;
        try {
            java.util.List<Callable<String>> jobs=new java.util.ArrayList<>();
            for(int i=1;i<255;i++) {
                String ip=prefix+i;
                jobs.add(() -> { if(request(ip,"api/ping",420)) return ip; throw new IOException(); });
            }
            result=pool.invokeAny(jobs,18,TimeUnit.SECONDS);
        } catch(Exception ignored) {} finally { pool.shutdownNow(); }
        String found=result;
        runOnUiThread(() -> {
            if (!d.isShowing()) return;
            d.getButton(-3).setEnabled(true);
            if(found!=null) input.setText(found);
            d.setMessage(found==null ? "Hub bulunamadı. Adresi elle gir." : "AfterGlow bulundu. Adresi doğrulayıp bağlan.");
        });
    }
    protected void onDestroy() {
        generation++;
        worker.shutdownNow();
        if(web!=null) web.destroy();
        super.onDestroy();
    }
}
