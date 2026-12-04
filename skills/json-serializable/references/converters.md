# Custom wire formats

Choose the conversion at the boundary where the wire format changes.

| Situation | Approach |
| --- | --- |
| One field uses a different representation | Set `@JsonKey(fromJson: ..., toJson: ...)` on the field. Use top-level or static functions. The decoder takes the wire value and returns the field type. The encoder reverses that mapping. |
| Several fields use the same representation | Implement `JsonConverter<DartType, WireType>` once. Give it a const constructor so it can be used as an annotation. |
| You own the nested type and its representation applies everywhere | Give it a `fromJson` constructor and a `toJson` method. Use the parent's `explicitToJson` option when its returned map must already contain the converted child. |

## Unix timestamps

The API below sends integer seconds since the Unix epoch. The converter makes the unit and UTC interpretation explicit. Encoding drops subsecond precision, so a round-trip test should use the precision promised by the API.

```dart
import 'package:json_annotation/json_annotation.dart';

part 'event.g.dart';

class EpochSeconds implements JsonConverter<DateTime, int> {
  const EpochSeconds();

  @override
  DateTime fromJson(int seconds) =>
      DateTime.fromMillisecondsSinceEpoch(seconds * 1000, isUtc: true);

  @override
  int toJson(DateTime value) =>
      (value.millisecondsSinceEpoch / 1000).floor();
}

@JsonSerializable()
class Event {
  Event(this.startsAt, this.serverId);

  @EpochSeconds()
  @JsonKey(name: 'starts_at')
  final DateTime startsAt;

  @JsonKey(name: 'id', includeToJson: false)
  final String? serverId;

  factory Event.fromJson(Map<String, dynamic> json) => _$EventFromJson(json);
  Map<String, dynamic> toJson() => _$EventToJson(this);
}
```

## Read and write different fields

Here the server assigns the ID. Decoding retains it, and encoding omits it even when it has a value. `includeIfNull: false` would still send an assigned ID. For a write-only field, use `includeFromJson: false` and give the decoder a way to construct the object without that argument, such as an optional constructor parameter.

The directional options require `json_annotation` 4.8.0 and `json_serializable` 6.6.0. Generator 6.6.1 fixes a bug in `includeToJson: false`. For older projects, an explicit request map can list just the fields accepted by the endpoint.
