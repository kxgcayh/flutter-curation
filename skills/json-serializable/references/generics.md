# Generic API responses

A response such as `Page<T>` knows the shape of the page and its list. The caller knows how to decode each item. Set `genericArgumentFactories: true` on the wrapper and pass the item decoder and encoder through to the generated helpers.

```dart
import 'package:json_annotation/json_annotation.dart';

part 'page.g.dart';

@JsonSerializable(genericArgumentFactories: true)
class Page<T> {
  Page(this.items);

  final List<T> items;

  factory Page.fromJson(
    Map<String, dynamic> json,
    T Function(Object?) decodeItem,
  ) => _$PageFromJson(json, decodeItem);

  Map<String, dynamic> toJson(Object? Function(T) encodeItem) =>
      _$PageToJson(this, encodeItem);
}
```

The option was introduced in `json_annotation` 3.1.0 and `json_serializable` 3.5.0. Both tested package pairs support it.

For a page of shipments, call `Page<Shipment>.fromJson(json, (item) => Shipment.fromJson(item as Map<String, dynamic>))`. On output, call `page.toJson((shipment) => shipment.toJson())`. For a page of strings, decode with `(item) => item as String` and encode with `(item) => item`. Choose the callback for the endpoint's element type.

`explicitToJson` controls calls to known nested types. A generic wrapper still needs a conversion for its type parameter. Test with an object item and assert the nested output map. An empty page never calls the item converter.
