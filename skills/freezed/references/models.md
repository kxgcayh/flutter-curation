# Models

freezed accepts three syntaxes. Follow the one the project already uses.

| Syntax | freezed generates | Use when |
| --- | --- | --- |
| `factory` constructor (`= _Person`) | fields, `copyWith`, `==`, `hashCode`, `toString`, JSON wiring | the usual freezed model |
| Classic class (your own constructor and fields) | `copyWith`, `==`, `hashCode`, `toString`; no JSON | constructor logic, initializers, `super(...)` |
| Dart primary constructor (freezed 4, Dart 3.13+) | the same as classic | the project uses Dart 3.13 primary constructors |

## Factory-constructor models

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'person.freezed.dart';

@freezed
abstract class Person with _$Person {
  const factory Person(String name, {int? age}) = _Person;
}
```

- **Parameters become fields.** They can be positional, optional or named; `required` named parameters are the common style.
- **`const factory`** lets callers create `const` instances. Leave `const` out if any field's type isn't const-constructible.
- **The redirect target** (`_Person`) is generated. Keep it private for a single-constructor model; unions give each case a public name (see [unions.md](unions.md)).

### Getters and methods

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'person.freezed.dart';

@freezed
abstract class Person with _$Person {
  // Required for getters and methods: the generated class extends Person.
  const Person._();

  const factory Person({required String firstName, required String lastName}) = _Person;

  String get fullName => '$firstName $lastName';
}
```

Without `const Person._();` the build fails with `Getters require a MyClass._() constructor` (methods likewise).

### Asserts

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'person.freezed.dart';

@freezed
abstract class Person with _$Person {
  @Assert('name.isNotEmpty', 'name cannot be empty')
  factory Person({required String name, int? age}) = _Person;
}
```

- **`@Assert` takes the condition as a string** of Dart code, because a factory constructor can't hold `assert(...)` itself.
- **Drop `const` from the factory** unless the condition is a constant expression. freezed copies the assert into the generated `const` constructor, and `name.isNotEmpty` there fails with `Invalid constant value` (seen in freezed 3.2 and 4.0, even though the README example uses `const`).
- **Alternatively,** put a real `assert` in a `Person._({required this.name}) : assert(...)` constructor (see [non-constant defaults](#non-constant-defaults-and-super)).

### Default values

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'settings.freezed.dart';

@freezed
abstract class Settings with _$Settings {
  const factory Settings({
    @Default(false) bool darkMode,
    @Default(14) int fontSize,
    @Default(<String>[]) List<String> recentFiles,
  }) = _Settings;
}
```

With JSON, `@Default` also becomes the json_serializable default for a missing key.

### Non-constant defaults and `super`

Parameters of the private `._()` constructor are filled from the factory constructors by name:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'response.freezed.dart';

class Base {
  const Base(this.id);
  final String id;
}

@freezed
sealed class Response<T> extends Base with _$Response<T> {
  Response._(super.id, {DateTime? time}) : time = time ?? DateTime.now();

  factory Response.data(String id, T value, {DateTime? time}) = ResponseData<T>;
  factory Response.error(String id, Object error) = ResponseError<T>;

  final DateTime time;
}
```

- **`time` defaults to `DateTime.now()`,** which `@Default` can't express.
- **`super.id`** forwards to `Base`. A class that uses `extends` must have a `._()` constructor.
- **Factories may leave out** named optional `._()` parameters (`Response.error` has no `time`).

## Classic classes

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'point.freezed.dart';

@freezed
class Point with _$Point {
  const Point(this.x, this.y) : assert(x >= 0 && y >= 0);

  final int x;
  final int y;

  double get length => (x * x + y * y).toDouble();
}
```

- **A normal constructor and fields:** initializers, asserts, `super(...)` and getters work without a `._()` constructor.
- **No `abstract` keyword** is needed, since the class is concrete.
- **JSON isn't wired up for you:** add `@JsonSerializable()`, `fromJson` and `toJson` yourself (see [json.md](json.md#classic-classes)).

## Dart primary constructors (freezed 4, Dart 3.13+)

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'person.freezed.dart';

@freezed
class Person({required final String name, final int? age}) with _$Person;
```

This is Dart's own primary-constructor syntax: `final` parameters declare fields. freezed adds `copyWith`, `==`, `hashCode` and `toString`. It doesn't compile on Dart 3.12 or older, so check the SDK constraint before using it in a shared package.

## Mutable models: `@unfreezed`

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'draft.freezed.dart';

@unfreezed
abstract class Draft with _$Draft {
  factory Draft({required String title, required List<String> lines}) = _Draft;
}

void edit(Draft draft) {
  draft.title = 'Renamed';
  draft.lines.add('more'); // collections stay mutable too
}
```

- **Fields are settable,** and lists, maps and sets aren't wrapped.
- **No `==` / `hashCode`:** two drafts with the same values aren't equal.
- **No `const`:** remove it from the factory.
- **freezed 4 removed `final` inside factory parameters,** so an `@unfreezed` model can no longer make single fields immutable.

## Collections

With `@freezed`, `List`, `Map` and `Set` fields are exposed as unmodifiable views:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'cart.freezed.dart';

@freezed
abstract class Cart with _$Cart {
  const factory Cart(List<String> items) = _Cart;
}

Cart addItem(Cart cart, String item) {
  // cart.items.add(item) would throw an UnsupportedError.
  return cart.copyWith(items: [...cart.items, item]);
}
```

Opt out per class with `@Freezed(makeCollectionsUnmodifiable: false)`, or project-wide with the `make_collections_unmodifiable: false` builder option.

## copyWith

- **`copyWith(age: null)`** sets `age` to null; omitting `age` keeps the current value. This works for nullable fields without sentinel values.
- **On a union,** `copyWith` exists only for fields that every constructor shares. To copy a case-specific field, match the case first (see [unions.md](unions.md)).
- **Deep copy:** when a field is itself a freezed class, `copyWith` chains into it:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'company.freezed.dart';

@freezed
abstract class Company with _$Company {
  const factory Company({required String name, required Director director}) = _Company;
}

@freezed
abstract class Director with _$Director {
  const factory Director({required String name, Assistant? assistant}) = _Director;
}

@freezed
abstract class Assistant with _$Assistant {
  const factory Assistant({required String name}) = _Assistant;
}

Company rename(Company company) {
  final renamed = company.copyWith.director(name: 'Larry');
  // A nullable nested field returns null when absent: use ?.call.
  return renamed.copyWith.director.assistant?.call(name: 'John') ?? renamed;
}
```

## Docs and annotations on fields

Doc comments and annotations on a factory parameter are copied to the generated field, constructor parameter and `copyWith` parameter:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'user.freezed.dart';

@freezed
abstract class User with _$User {
  const factory User({
    /// Display name shown in the app bar.
    required String name,
    @Deprecated('Use name') String? nickname,
  }) = _User;
}
```

An annotation on the factory constructor itself (for example `@Deprecated`) applies to the generated class.
