package com.yusuf.afterglow.remote;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;
import java.util.List;

public class SendVideo extends Activity {
    static String videoId(Uri u) {
        if (u == null || !"https".equalsIgnoreCase(u.getScheme())) return null;
        String host = u.getHost();
        List<String> path = u.getPathSegments();
        String id = null;
        if ("youtu.be".equals(host) && path.size()==1) id=path.get(0);
        if ("youtube.com".equals(host) || "www.youtube.com".equals(host) || "m.youtube.com".equals(host)) {
            if ("/watch".equals(u.getPath())) id=u.getQueryParameter("v");
            else if (path.size()==2 && ("shorts".equals(path.get(0)) || "live".equals(path.get(0)))) id=path.get(1);
        }
        return id!=null && id.matches("[a-zA-Z0-9_-]{11}") ? id : null;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        String id=videoId(getIntent().getData());
        if (id==null) Toast.makeText(this,"Önce YouTube’da bir video aç",Toast.LENGTH_SHORT).show();
        else startActivity(new Intent(this, Main.class).setAction(Intent.ACTION_SEND)
                .setType("text/plain")
                .putExtra(Intent.EXTRA_TEXT,"https://www.youtube.com/watch?v="+id)
                .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP));
        finish();
    }
}
