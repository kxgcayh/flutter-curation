# Configuration, lints and migration

## Per class: `@Freezed(...)`

`@freezed` is `@Freezed()` with defaults. Pass options to change one class:

| Option | Default | Effect |
| --- | --- | --- |
| `copyWith` | `true` | generate `copyWith` |
| `equal` | `true` | generate `==` / `hashCode` |
| `toStringOverride` | `true` | generate `toString` |
| `fromJson` / `toJson` | when a `fromJson` factory exists | generate the JSON wiring |
| `makeCollectionsUnmodifiable` | `true` | wrap `List` / `Map` / `Set` fields in unmodifiable views |
| `when` / `map` | all variants, for classes with public factory constructors | `FreezedWhenOptions.none` / `FreezedMapOptions.none` turns them off; `FreezedWhenOptions(maybeWhen: false)` picks variants |
| `unionKey` | `'runtimeType'` | JSON discriminator key |
| `unionValueCase` | none | `FreezedUnionCase.snake`, `.pascal`, `.kebab`, `.screamingSnake` |
| `fallbackUnion` | none | constructor name used for unknown discriminator values |
| `genericArgumentFactories` | `false` | `fromJson` / `toJson` take converters for type parameters |

## Project-wide: `build.yaml`

The same options in snake case, under the `freezed` builder:

```yaml
targets:
  $default:
    builders:
      freezed:
        options:
          union_key: type
          union_value_case: snake
          when: false
          map: false
          make_collections_unmodifiable: true
```

- **Annotation options override `build.yaml`.**
- **`format: true`** formats `*.freezed.dart` and slows the build. By default (`false`), the output is wrapped in `// dart format off` / `on`, so `dart format` leaves it alone.
- **`when: false` / `map: false`** turn off all legacy pattern-matching variants. Don't set them while the code still calls `.when` or `.map`.

## Lints: freezed_lint (analyzer plugin)

Since freezed_lint 0.1.0 it's an analyzer plugin, no longer a `custom_lint` package. It needs Dart 3.10+ (Flutter 3.38+). Enable it in `analysis_options.yaml`; it doesn't go in `pubspec.yaml`:

```yaml
plugins:
  freezed_lint: ^0.1.0
```

It reports `freezed_missing_mixin` and `freezed_missing_private_empty_constructor` in the IDE and in `dart analyze`. Silence one with `// ignore: freezed_lint/freezed_missing_mixin`. Older guides that add `custom_lint` and `freezed_lint` to `dev_dependencies` describe 0.0.x.

## Build errors

| Message | Fix |
| --- | --- |
| `Missing concrete implementation of 'getter ...'` on a `@freezed class` | add `abstract` (one constructor) or `sealed` (union): required since 3.0 |
| ``Classes using @freezed must use `with _$X` `` | add `with _$X` (and `<T>` for generics: `with _$X<T>`) |
| `Getters require a MyClass._() constructor` (or methods) | add `const X._();` |
| `The name '_X' isn't a type ...` / `Target of URI doesn't exist: 'x.freezed.dart'` | the build didn't run or failed for this file: run build_runner and read its first `E` line |
| `_$XFromJson isn't defined` | add `part 'x.g.dart';` and `json_serializable`, or check the `fromJson` factory uses `=>` |
| `Could not generate _$XFromJson because both X and ... would want to generate it` | a union case's redirect name equals the class name: rename it |
| `The annotation 'JsonKey.new' can only be used on fields or getters` | json_annotation < 4.10: see [json.md](json.md#invalid_annotation_target) |

One failing class stops generation for its whole file, so other classes in that file report "undefined" errors too.

## Migrating 2.x → 3.x

1. **Add `abstract` or `sealed`** to every factory-constructor class: `abstract` for one constructor, `sealed` for unions.
2. **Pattern matching:** 3.0 dropped `when` / `map`; 3.1 restored them. On 3.1+ existing calls keep working. Migrate them to `switch` over time:

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'shape.freezed.dart';

@freezed
sealed class Shape with _$Shape {
  const factory Shape.circle(double radius) = Circle;
  const factory Shape.square(double side) = Square;
}

// Before: shape.map(circle: (c) => ..., square: (s) => ...)
double area(Shape shape) => switch (shape) {
  Circle(:final radius) => 3.14159 * radius * radius,
  Square(:final side) => side * side,
};
```

3. **`._()` constructors may now take parameters** (non-constant defaults, `super`), and classic classes are supported ([models.md](models.md)).
4. **Raise constraints together:** `freezed: ^3.2.0` and `freezed_annotation: ^3.1.0`. freezed 3.2 needs Dart 3.8.

## Migrating 3.x → 4.x

- **Needs Dart 3.13** (Flutter 3.47+) and analyzer 13/14. Keep `freezed: ^3.2.0` on older SDKs; `freezed_annotation` stays at 3.1.
- **`final` is no longer allowed inside factory parameters.** This is a Dart 3.13 syntax change, and it means an `@unfreezed` model can't keep single fields immutable.
- **Dart primary-constructor classes are supported** (`class X({required final int a}) with _$X;`), and `@override` is no longer needed on their fields (4.0.1).
- **Nothing else changes for factory-constructor models.** Rebuild, then fix what the analyzer reports.
