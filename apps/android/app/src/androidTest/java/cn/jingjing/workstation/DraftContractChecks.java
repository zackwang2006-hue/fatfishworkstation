package cn.jingjing.workstation;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;
import java.nio.charset.StandardCharsets;
import java.util.Iterator;

/** Exact cross-language traces, compared independently of DraftState.equal. */
final class DraftContractChecks {
    interface Reporter { void passed(String name) throws Exception; }

    static int run(Context instrumentationContext, Reporter reporter) throws Exception {
        JSONObject fixture;
        try (java.io.InputStream source = instrumentationContext.getAssets().open("draft-fixtures.json")) {
            fixture = new JSONObject(new String(source.readAllBytes(), StandardCharsets.UTF_8));
        }
        if (fixture.getInt("schema_version") != 1) throw new AssertionError("Unknown draft fixture version");
        JSONArray cases = fixture.getJSONArray("cases");
        for (int i = 0; i < cases.length(); i++) {
            JSONObject sample = cases.getJSONObject(i), state = null;
            JSONArray steps = sample.getJSONArray("steps");
            for (int j = 0; j < steps.length(); j++) {
                JSONObject step = steps.getJSONObject(j), args = step.getJSONObject("args"), input = state;
                Object before = input == null ? JSONObject.NULL : new JSONObject(input.toString());
                JSONObject originalArgs = new JSONObject(args.toString());
                String path = sample.getString("name") + " step " + j + " " + step.getString("op");
                try {
                    JSONObject result = apply(step.getString("op"), input, args);
                    if (step.has("error")) throw new AssertionError(path + ": expected " + step.getString("error"));
                    state = result;
                } catch (Exception failure) {
                    String code = failure instanceof DraftState.Failure ? ((DraftState.Failure) failure).code
                            : failure instanceof Api.Failure ? ((Api.Failure) failure).code : failure.getMessage();
                    if (!step.has("error") || !step.getString("error").equals(code)) {
                        throw new AssertionError(path + ": unexpected " + code, failure);
                    }
                }
                same(before, input == null ? JSONObject.NULL : input, path + " input mutation");
                same(originalArgs, args, path + " arguments mutation");
                same(step.get("expected"), state == null ? JSONObject.NULL : state, path + " state");
                if (state != null) {
                    // Simulate persisted JSON reconstruction between every transition.
                    state = new JSONObject(state.toString());
                    same(state, DraftState.validate(state), path + " reconstructed state");
                }
            }
            reporter.passed("shared draft " + sample.getString("name"));
        }
        return cases.length();
    }

    private static JSONObject apply(String op, JSONObject state, JSONObject args) throws Exception {
        switch (op) {
            case "createDraft": return DraftState.create(args);
            case "editDraft": return DraftState.edit(state, args);
            case "prepareDraft": return DraftState.prepare(state, args);
            case "adoptInflightDraft": return DraftState.adopt(state, args);
            case "ackDraft": return DraftState.ack(state, args);
            case "reconcileDraft": return DraftState.reconcile(state, args);
            case "resolveDraft": return DraftState.resolve(state, args);
            case "copyDraft": return DraftState.copyAs(state, args);
            default: throw new AssertionError("Unknown draft operation " + op);
        }
    }

    private static void same(Object expected, Object actual, String path) throws Exception {
        if (expected == JSONObject.NULL || expected == null) {
            if (actual != JSONObject.NULL && actual != null) throw new AssertionError(path + ": expected null");
        } else if (expected instanceof JSONObject) {
            if (!(actual instanceof JSONObject)) throw new AssertionError(path + ": expected object");
            JSONObject a = (JSONObject) expected, b = (JSONObject) actual;
            if (a.length() != b.length()) throw new AssertionError(path + ": field count");
            Iterator<String> keys = a.keys();
            while (keys.hasNext()) {
                String key = keys.next();
                if (!b.has(key)) throw new AssertionError(path + ": missing " + key);
                same(a.get(key), b.get(key), path + "." + key);
            }
        } else if (expected instanceof JSONArray) {
            if (!(actual instanceof JSONArray)) throw new AssertionError(path + ": expected array");
            JSONArray a = (JSONArray) expected, b = (JSONArray) actual;
            if (a.length() != b.length()) throw new AssertionError(path + ": array length");
            for (int i = 0; i < a.length(); i++) same(a.get(i), b.get(i), path + "[" + i + "]");
        } else if (expected instanceof Number && actual instanceof Number) {
            if (((Number) expected).doubleValue() != ((Number) actual).doubleValue()) throw new AssertionError(path + ": number mismatch");
        } else if (!expected.equals(actual)) throw new AssertionError(path + ": value mismatch");
    }
}
