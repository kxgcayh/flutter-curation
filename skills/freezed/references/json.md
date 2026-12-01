# JSON (with json_serializable)

freezed doesn't write JSON code itself. When a factory-constructor class declares `fromJson`, freezed annotates the generated class for json_serializable, which writes `*.g.dart`.

```sh
flutter pub add freezed_annotation json_annotation dev:build_runner dev:freezed dev:json_serializable
```

`pub add` picks versions that match each other and the SDK. Keep the generator and its annotation package on matching versions when you upgrade.

## One model

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'user.freezed.dart';
part 'user.g.dart';

@freezed
abstract class User with _$User {
  const factory User({
    required String id,
    @JsonKey(name: 'display_name') required String displayName,
    @Default(false) bool admin,
  }) = _User;

  factory User.fromJson(Map<String, dynamic> json) => _$UserFromJson(json);
}

Map<String, dynamic> roundTrip(Map<String, dynamic> json) => User.fromJson(json).toJson();
```

- **`fromJson` must be a `=>` factory** calling `_$UserFromJson(json)`. freezed then adds `toJson()` to the model; don't declare `toJson` yourself.
- **Annotations on parameters** (`@JsonKey(...)`) are copied to the generated fields.
- **`@JsonSerializable(...)` on the factory constructor** passes json_serializable options for this class, e.g. `@JsonSerializable(explicitToJson: true)`.
- **`@Default`** becomes the value used when the key is missing.

### `invalid_annotation_target`

freezed reads json_serializable annotations from places their `@Target` doesn't list, so the analyzer warns, although the generated code is correct:
- **`@JsonSerializable(...)` on the factory constructor** always warns `The annotation 'JsonSerializable.new' can only be used on classes`.
- **`@JsonKey` on a factory parameter** warns `... can only be used on fields or getters` with json_annotation before 4.10. 4.10 added parameters as a target.

Silence it per line with `// ignore: invalid_annotation_target`, or project-wide:

```yaml
# analysis_options.yaml
analyzer:
  errors:
    invalid_annotation_target: ignore
```

## Nested models and lists

json_serializable's `toJson` puts nested objects into the map as objects, not maps, unless `explicitToJson` is on. That matters when the result goes through `jsonEncode` with a custom encoder, or is compared as plain maps:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'order.freezed.dart';
part 'order.g.dart';

@freezed
abstract class Line with _$Line {
  const factory Line(String sku, int quantity) = _Line;

  factory Line.fromJson(Map<String, dynamic> json) => _$LineFromJson(json);
}

@freezed
abstract class Order with _$Order {
  // @JsonSerializable only targets classes, so the analyzer flags it here; it still works.
  // ignore: invalid_annotation_target
  @JsonSerializable(explicitToJson: true)
  const factory Order(String id, List<Line> lines) = _Order;

  factory Order.fromJson(Map<String, dynamic> json) => _$OrderFromJson(json);
}
```

Project-wide, set `explicit_to_json: true` under the `json_serializable` builder options in `build.yaml`.

## Unions

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'event.freezed.dart';
part 'event.g.dart';

@Freezed(unionKey: 'type', unionValueCase: FreezedUnionCase.snake, fallbackUnion: 'unknown')
sealed class Event with _$Event {
  const factory Event.signedIn(String userId) = SignedIn;

  @FreezedUnionValue('logout')
  const factory Event.signedOut() = SignedOut;

  const factory Event.unknown() = UnknownEvent;

  factory Event.fromJson(Map<String, dynamic> json) => _$EventFromJson(json);
}
```

- **The discriminator key** is `runtimeType` by default; `unionKey` renames it. `toJson()` writes it too.
- **Its value** is the constructor name (`signedIn`; `default` for an unnamed constructor). `unionValueCase` converts it (`none`, `kebab`, `pascal`, `snake`, `screaming_snake`), and `@FreezedUnionValue('...')` sets one case explicitly. So the event above reads `{"type": "signed_in", "userId": "u1"}` and `{"type": "logout"}`.
- **An unknown value throws** `CheckedFromJsonException` (`Invalid union type "..."!`). Set `fallbackUnion: 'unknown'` to map it to a case instead, so new server-side types don't crash old clients.
- **If the JSON has no discriminator,** write a `JsonConverter` that picks the case from the fields, and apply it to the field that holds the union.

## Generic models

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'page.freezed.dart';
part 'page.g.dart';

@Freezed(genericArgumentFactories: true)
abstract class Page<T> with _$Page<T> {
  const factory Page({required List<T> items, required int total}) = _Page<T>;

  factory Page.fromJson(Map<String, dynamic> json, T Function(Object?) fromJsonT) =>
      _$PageFromJson(json, fromJsonT);
}

Page<String> parseNames(Map<String, dynamic> json) => Page.fromJson(json, (o) => o! as String);
```

With `genericArgumentFactories`, `toJson` takes the matching `Object? Function(T)` argument: `page.toJson((name) => name)`.

## Classic classes

freezed doesn't add JSON to [classic classes](models.md#classic-classes). Annotate them for json_serializable yourself:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'tag.freezed.dart';
part 'tag.g.dart';

@freezed
@JsonSerializable()
class Tag with _$Tag {
  const Tag(this.label);

  factory Tag.fromJson(Map<String, dynamic> json) => _$TagFromJson(json);

  final String label;

  Map<String, dynamic> toJson() => _$TagToJson(this);
}
```
