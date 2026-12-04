---
name: json-serializable
description: Write, review or debug generated JSON mappings for ordinary Dart classes using json_serializable and json_annotation. Use for @JsonSerializable, @JsonKey, .g.dart serialization, field names, missing and null keys, enum fallbacks, nested objects, custom converters, generic API responses and checked decoding errors.
metadata:
  version: "0.6.0"
  docs-read: "2026-12-04"
  docs-source: "github.com/google/json_serializable.dart@32706b930ba68767cc5e8f683eeed801d47b0f9a: json_serializable README, CHANGELOG, lib and tests, json_annotation lib and CHANGELOG. pub.dev version metadata for both packages"
  validated-against: "Flutter 3.32.8: json_serializable 6.11.2 + json_annotation 4.9.0. Flutter 3.50.1: json_serializable 6.15.2 + json_annotation 4.12.0."
---

# json-serializable

`json_serializable` generates the conversion between a Dart model and a JSON map. The model imports `json_annotation` and calls the generated functions from its `fromJson` factory and `toJson` method.

## Step 1: inspect the project

| Look at | Why |
| --- | --- |
| `pubspec.yaml` and `pubspec.lock` | Keep `json_annotation` under dependencies and `json_serializable` and `build_runner` under dev dependencies. Check the resolved annotation and generator versions before choosing options. |
| Existing model and `build.yaml` | Follow the project's names and defaults. Explicit `@JsonSerializable` options override the builder options for that class. `@JsonKey` can override applicable options for one field. |
| Sample API payloads | Check whether the key can be missing, present with `null`, or present with a value. Check the actual JSON values used for enums. |

| Flutter tested | `json_serializable` | `json_annotation` | `build_runner` |
| --- | --- | --- | --- |
| 3.32.8 | 6.11.2 | 4.9.0 | 2.15.1 |
| 3.50.1 | 6.15.2 | 4.12.0 | 2.17.1 |

These are fixture resolutions. In an app, follow its own lockfile. If the generator warns that the declared `json_annotation` range allows versions below its minimum, raise that lower bound to match the generator your project supports. A compatible locked version alone does not clear that warning.

## Core rules

- **Wire the generated part.** For `shipment.dart`, declare `part 'shipment.g.dart';` and use the generated `_$ShipmentFromJson` and `_$ShipmentToJson` helpers. Run `dart run build_runner build` from the package directory. Use the build-runner skill for stale output and builder configuration.
- **Put `@JsonKey` on the field for broad compatibility.** The generator reads constructor parameter annotations from `json_serializable` 6.11.0, but `JsonKey` only allows the parameter target from `json_annotation` 4.10.0. Every 6.11.x release requires `json_annotation` below 4.10.0, so the first working pair is `json_serializable` 6.12.0 with `json_annotation` 4.10.0. Below that pair, use field annotations. Use the freezed skill for Freezed models and unions.
- **Choose what a missing value means.** `defaultValue` fills both an absent key and explicit `null`. Exception from `json_serializable` 6.15.0: on an enum field, an explicit `null` that maps to a `@JsonValue(null)` member decodes to that member, not `defaultValue`. `required: true` checks that the key exists. `disallowNullValue: true` rejects a present key with a null value. Combine the last two when the key must exist and have a value.
- **Handle unknown enum values deliberately.** `unknownEnumValue` can map a new server value to a sentinel enum member. The original token is lost. If it must survive a read and write, keep the raw string or use a converter that preserves it.
- **Check the map you return.** Set `explicitToJson: true` when callers need nested objects in `toJson()` to be maps immediately. Test the output map before encoding it as text. Set `checked: true` when callers need `CheckedFromJsonException` for malformed input and inspect `innerError` for the underlying failure.

## References

| Task | Read |
| --- | --- |
| Generate an API response model that handles unknown status values, missing and null keys, and nested data | [Shipment model](references/shipment.md) |
| Convert timestamps and control which fields are read or written | [Custom wire formats](references/converters.md) |
| Decode and encode lists of typed items in a generic response | [Generic API responses](references/generics.md) |
| Set package defaults or diagnose unexpected generated output | [Configuration and diagnosis](references/configuration.md) |
