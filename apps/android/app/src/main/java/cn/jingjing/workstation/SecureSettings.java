package cn.jingjing.workstation;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Device credential only. Model credentials never enter this application. */
final class SecureSettings {
    private final String alias;
    private final SharedPreferences prefs;
    SecureSettings(Context context) { this(context, "device-token.v1"); }
    SecureSettings(Context context, String namespace) { alias = "jingjing." + namespace; prefs = context.getSharedPreferences("secure-settings." + namespace, Context.MODE_PRIVATE); }
    String url() { return prefs.getString("url", "http://127.0.0.1:4180"); }
    void url(String value) { if (!prefs.edit().putString("url", value).commit()) throw new IllegalStateException("设置保存失败"); }
    boolean hasToken() { return prefs.contains("token"); }
    private SecretKey key() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore"); store.load(null);
        if (store.containsAlias(alias)) return (SecretKey) store.getKey(alias, null);
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return generator.generateKey();
    }
    String encrypted(String name) throws Exception {
        String value=prefs.getString(name,null);if(value==null)return "";
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.decode(prefs.getString(name+".iv",""),Base64.NO_WRAP)));
        return new String(cipher.doFinal(Base64.decode(value,Base64.NO_WRAP)),java.nio.charset.StandardCharsets.UTF_8);
    }
    void encrypted(String name,String value)throws Exception{
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key());
        if(!prefs.edit().putString(name,Base64.encodeToString(cipher.doFinal(value.getBytes(java.nio.charset.StandardCharsets.UTF_8)),Base64.NO_WRAP)).putString(name+".iv",Base64.encodeToString(cipher.getIV(),Base64.NO_WRAP)).commit())throw new IllegalStateException("加密设置保存失败");
    }
    void connection(String address,String token,org.json.JSONObject device)throws Exception{
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key());
        if(!prefs.edit().putString("url",address).putString("token",Base64.encodeToString(cipher.doFinal(token.getBytes(java.nio.charset.StandardCharsets.UTF_8)),Base64.NO_WRAP)).putString("iv",Base64.encodeToString(cipher.getIV(),Base64.NO_WRAP)).putString("device",device.toString()).commit())throw new IllegalStateException("设备设置保存失败");
    }
    org.json.JSONObject device()throws Exception{return new org.json.JSONObject(prefs.getString("device","{}"));}
    void token(String token) throws Exception {
        if(token.isEmpty()){if(!prefs.edit().remove("token").remove("iv").commit())throw new IllegalStateException("设备凭据清除失败");return;}
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding"); cipher.init(Cipher.ENCRYPT_MODE, key());
        String encrypted = Base64.encodeToString(cipher.doFinal(token.getBytes(java.nio.charset.StandardCharsets.UTF_8)), Base64.NO_WRAP);
        String iv = Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP);
        if (!prefs.edit().putString("token", encrypted).putString("iv", iv).commit()) throw new IllegalStateException("设备凭据保存失败");
    }
    String token() throws Exception {
        String encrypted = prefs.getString("token", null); if (encrypted == null) return "";
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, Base64.decode(prefs.getString("iv", ""), Base64.NO_WRAP)));
        return new String(cipher.doFinal(Base64.decode(encrypted, Base64.NO_WRAP)), java.nio.charset.StandardCharsets.UTF_8);
    }
}
