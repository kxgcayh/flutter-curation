# Unions and pattern matching

A union is a `sealed` freezed class with several factory constructors. Each constructor's redirect name (`= Loading`) becomes a public subclass, so Dart's `switch` can match it exhaustively.

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'load_state.freezed.dart';

@freezed
sealed class LoadState with _$LoadState {
  const factory LoadState.loading() = Loading;
  const factory LoadState.data(List<String> items) = Data;
  const factory LoadState.error(String message, {@Default(false) bool retryable}) = Failure;
}

String describe(LoadState state) => switch (state) {
  Loading() => 'Loading',
  Data(:final items) => '${items.length} items',
  Failure(:final message, retryable: true) => '$message (tap to retry)',
  Failure(:final message) => message,
};
```

- **Use `sealed`, not `abstract`,** so `switch` is exhaustive: adding a constructor makes every `switch` that misses it a compile error.
- **Name the cases** so they don't clash with your other types. Here `Failure` avoids Dart's `Error`.
- **Prefer `switch` expressions or `if (x case Data(:final items))`** over `is` / `as` casts.

## Shared fields

A field that every constructor declares (same name and type) is available on the base type, and so is its `copyWith` parameter:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'place.freezed.dart';

@freezed
sealed class Place with _$Place {
  const factory Place.person(String name, int age) = Person;
  const factory Place.city(String name, int population) = City;
}

Place rename(Place place) {
  print(place.name); // shared: fine
  // place.age doesn't compile: only Person has age.
  return switch (place) {
    Person() => place.copyWith(name: place.name.toUpperCase(), age: place.age + 1),
    City() => place.copyWith(name: place.name.toUpperCase()),
  };
}
```

## Interfaces and mixins on one case

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'area.freezed.dart';

abstract interface class Populated {
  int get population;
}

@freezed
sealed class Area with _$Area {
  const factory Area.park(String name) = Park;

  @Implements<Populated>()
  const factory Area.city(String name, int population) = Town;
}
```

- **`@Implements<T>()` / `@With<T>()`** add an interface or mixin to that case only. The case must provide the members, usually as constructor fields.
- **For a generic type argument** (`AdministrativeArea<T>`), use `@Implements.fromString('AdministrativeArea<T>')`.
- **You can't use other freezed classes here:** freezed classes can't be implemented or extended.

## Writing one case yourself ("ejecting")

Declare a class with the redirect name in the same file, and freezed uses it instead of generating that case:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'result.freezed.dart';

@freezed
sealed class Result<T> with _$Result<T> {
  const Result._();
  const factory Result.ok(T value) = ResultOk<T>;
  const factory Result.failure(Object error) = ResultFailure<T>;
}

@freezed
abstract class ResultOk<T> extends Result<T> with _$ResultOk<T> {
  const ResultOk._() : super._();
  const factory ResultOk(T value) = _ResultOk<T>;

  bool get isEmpty => value == null;
}
```

## Legacy `when` / `map`

freezed 3.0 removed `when`, `maybeWhen`, `whenOrNull`, `map`, `maybeMap` and `mapOrNull`; 3.1 brought them back. They are generated for classes with public factory constructors unless turned off.

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'status.freezed.dart';

@freezed
sealed class Status with _$Status {
  const factory Status.idle() = Idle;
  const factory Status.busy(int progress) = Busy;
}

String legacy(Status status) => status.when(
  idle: () => 'idle',
  busy: (progress) => 'busy $progress%',
);

String modern(Status status) => switch (status) {
  Idle() => 'idle',
  Busy(:final progress) => 'busy $progress%',
};
```

- **Keep `when` / `map`** where the project already uses them; write `switch` in new code.
- **To stop generating them,** pass `@Freezed(when: FreezedWhenOptions.none, map: FreezedMapOptions.none)`, or set the `when` / `map` builder options to `false` in `build.yaml`.
