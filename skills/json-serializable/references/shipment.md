# Shipment model

Save this example as `shipment.dart`. The contract requires a non-null `id`, accepts new status strings as `ShipmentStatus.unknown`, and treats a missing or null `retry_count` as zero. It produces a map with a nested destination map.

```dart
import 'package:json_annotation/json_annotation.dart';

part 'shipment.g.dart';

enum ShipmentStatus { queued, shipped, unknown }

@JsonSerializable(checked: true, explicitToJson: true)
class Shipment {
  Shipment({
    required this.id,
    required this.status,
    required this.destination,
    required this.retryCount,
  });

  @JsonKey(required: true, disallowNullValue: true)
  final String id;

  @JsonKey(unknownEnumValue: ShipmentStatus.unknown)
  final ShipmentStatus status;

  final Destination destination;

  @JsonKey(name: 'retry_count', defaultValue: 0)
  final int retryCount;

  factory Shipment.fromJson(Map<String, dynamic> json) =>
      _$ShipmentFromJson(json);

  Map<String, dynamic> toJson() => _$ShipmentToJson(this);
}

@JsonSerializable()
class Destination {
  Destination({required this.city});

  final String city;

  factory Destination.fromJson(Map<String, dynamic> json) =>
      _$DestinationFromJson(json);

  Map<String, dynamic> toJson() => _$DestinationToJson(this);
}
```

Run `dart run build_runner build`. Test `toJson()` against the map expected by the API. An input status of `future_status` becomes `ShipmentStatus.unknown` and encodes as `unknown`. A missing `id` causes a `MissingRequiredKeysException`. An explicit null `id` causes a `DisallowedNullValueException`. Checked decoding exposes each as the `innerError` of `CheckedFromJsonException`.
