# Configuration and diagnosis

## Choose the scope

| Desired change | Where to set it |
| --- | --- |
| One endpoint calls a field `retry_count` | Set `@JsonKey(name: 'retry_count')` on that field. This also overrides a class-wide naming convention. |
| Every field in a model uses snake case | Set `@JsonSerializable(fieldRename: FieldRename.snake)` on that class. Check existing wire names before changing a model already used by clients. |
| All generated models in the build target need checked decoding | Set `checked: true` under `targets → $default → builders → json_serializable → options` in the package's `build.yaml`. An explicit class setting takes precedence. |
| One endpoint adds unknown keys as it evolves | Keep the default `disallowUnrecognizedKeys: false` for that model. Enable strict key validation only when the contract requires rejecting additional keys. |

## Trace a surprising result

| Symptom | What to inspect |
| --- | --- |
| A nested object remains inside a returned map | Inspect `model.toJson()` before calling `jsonEncode`. Encoding to text can invoke a child's `toJson` later. Test the map directly when handing it to a database or another map consumer. |
| A response decodes successfully but the outgoing payload has a different status | Check `unknownEnumValue` and the enum's encoded values. A fallback loses the original token. Test a value newer than the client. |
| A missing key and an explicit null both became zero | Look for `JsonKey.defaultValue`. If the distinction matters, inspect `containsKey` on the original input before decoding. |
| A field is absent from generated output | Check `includeToJson`, `includeIfNull`, the actual value, and the effective builder options. Regenerate and inspect the generated helper for that model. |
| A conversion throws during checked decoding | Inspect `CheckedFromJsonException.innerError`. A missing required key and a present null can have different causes. Reproduce with the smallest payload that exercises that field. |

Use the build-runner skill when the generated helper is missing or stale.
