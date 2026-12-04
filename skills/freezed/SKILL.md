---
name: freezed
description: Write, review, debug or migrate Dart and Flutter data classes and unions with freezed (@freezed, @unfreezed, @Freezed options, factory constructors with _$Class mixins, abstract and sealed classes, copyWith and deep copy, ==/hashCode/toString, @Default, @Assert, private MyClass._() constructors, union types with switch pattern matching, legacy when/map, fromJson/toJson with json_serializable, unionKey and runtimeType, generic JSON, Dart 3.13 primary constructors, freezed_lint). Use for freezed models and unions, their JSON, and upgrades from freezed 2 to 3 and 3 to 4. Use the build-runner skill for running and configuring the build, and the riverpod skill for state that holds freezed models.
metadata:
  version: "0.6.0"
  docs-read: "2026-11-26"
  docs-source: "github.com/rrousselGit/freezed@0de587e (2026-11-24): packages/freezed README, CHANGELOG, migration_guide.md, build.yaml, lib/src; packages/freezed_annotation lib and CHANGELOG; packages/freezed_lint README; pub.dev version metadata for freezed, freezed_annotation, freezed_lint, json_annotation"
  validated-against: "freezed 4.0.3 + json_serializable 6.15.2 on Flutter 3.50.1 (CI, including the Dart 3.13 primary-constructor block); 3.2.5 + 6.15.2 on Flutter 3.44.9 (and 4.0.0-dev.3 with a broad range); 3.2.3 + 6.11.2 on Flutter 3.32.8"
---

# freezed

freezed generates the boilerplate of immutable data classes and unions: fields, `copyWith`, `==` / `hashCode`, `toString`, and (with json_serializable) `fromJson` / `toJson`. You write a class with a `factory` constructor; build_runner writes `*.freezed.dart` (and `*.g.dart` for JSON).

## Step 1: inspect the project

From this skill's folder, run `python3 scripts/inspect_project.py --project "/absolute/path/to/project"`. The [inspection script](scripts/inspect_project.py) uses the Python 3 standard library and prints a JSON report without changing the project. If Python or the script is unavailable, check these items by hand:

| Look at | Why |
| --- | --- |
| `pubspec.lock` → `freezed`, `freezed_annotation` | 3.x and 4.x differ (table below); 2.x code needs migrating |
| existing `@freezed` classes | follow their style: `factory` constructors, classic classes, or Dart 3.13 primary constructors |
| `json_serializable` in `dev_dependencies` | needed for `fromJson` / `toJson` |
| `.when(` / `.map(` / `.maybeWhen(` calls | legacy pattern matching; keep or migrate to `switch` |
| `build.yaml` → `freezed:` options | project-wide defaults that change what's generated |
| `json_annotation` version | below 4.10, `@JsonKey` on constructor parameters triggers `invalid_annotation_target` |

### Versions

| Flutter (Dart) | freezed | Notes |
| --- | --- | --- |
| 3.32 – 3.44 (Dart 3.8 – 3.12) | 3.2.x | 3.2.3 on Flutter 3.32; 3.2.5 on 3.44 with `freezed: ^3.2.0` |
| 3.47+ (Dart 3.13+) | 4.x | needs Dart 3.13; adds Dart primary-constructor classes |

On Flutter 3.44, a range that admits 4.x (`any`, `>=3.0.0 <5.0.0`) resolves the prerelease **4.0.0-dev.3**, because the stable 4.x releases need Dart 3.13. Use `freezed: ^3.2.0` there.

## Minimal model

```dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'person.freezed.dart';
part 'person.g.dart';

@freezed
abstract class Person with _$Person {
  const factory Person({
    required String name,
    int? age,
    @Default(<String>[]) List<String> tags,
  }) = _Person;

  factory Person.fromJson(Map<String, dynamic> json) => _$PersonFromJson(json);
}

void example() {
  final person = Person(name: 'Ada', age: 36);
  final older = person.copyWith(age: 37);
  final noAge = person.copyWith(age: null); // sets age to null
  assert(person == Person(name: 'Ada', age: 36)); // value equality
  print('$older $noAge ${person.toJson()}');
}
```

Dependencies: `freezed_annotation` (+ `json_annotation`) in `dependencies`; `freezed`, `build_runner` (+ `json_serializable`) in `dev_dependencies`. Then run `dart run build_runner build` (see the build-runner skill).

## Core rules

1. **Mark the class `abstract` (one constructor) or `sealed` (a union),** and add `with _$ClassName`. Since freezed 3.0 a plain `class` fails with `Missing concrete implementation of 'getter ...'`.
2. **Add `part 'file.freezed.dart';`,** plus `part 'file.g.dart';` when the class has `fromJson`. The `fromJson` factory must use `=>` with `_$ClassFromJson(json)`; freezed then generates `toJson`.
3. **Getters, methods or `extends` need a private constructor** `const ClassName._();`. Without it, the build fails with `Getters require a MyClass._() constructor`.
4. **Defaults go in `@Default(value)`,** not `= value` (factory parameters can't have defaults). For non-constant defaults or `super(...)`, add parameters to the `._()` constructor ([models.md](references/models.md#non-constant-defaults-and-super)).
5. **Read union-specific fields with `switch`** on the generated subclasses (`Loading()`, `Data(:final value)`). Only fields shared by every constructor are available on the base type. `when` / `map` are still generated (removed in 3.0, back in 3.1), but `switch` is the default for new code.
6. **Collections are unmodifiable by default** with `@freezed`: `person.tags.add(...)` throws. Use `copyWith(tags: [...person.tags, x])`, or `@Freezed(makeCollectionsUnmodifiable: false)`.
7. **`copyWith(field: null)` sets null;** leaving a parameter out keeps it. Nested freezed fields get deep copy: `company.copyWith.director(name: 'x')`.
8. **Use `@unfreezed` only for mutable models.** It drops `==` / `hashCode` (identity equality) and `const`.
9. **Never edit `*.freezed.dart`.** After changing a model, rebuild before analyzing or testing.

## Choosing a shape

| Need | Write |
| --- | --- |
| Immutable model with `copyWith` / `==` | `@freezed abstract class X with _$X { const factory X(...) = _X; }` |
| Several mutually exclusive states | `@freezed sealed class S with _$S` with one named `factory` per state, each `= StateName` |
| JSON for a union | `fromJson` on the sealed class; the `runtimeType` key (or `unionKey`) picks the constructor |
| Logic, constructor bodies, `super(...)` | a classic class (`@freezed class X with _$X { X(this.a); final int a; }`) or a `._()` constructor |
| Mutable fields | `@unfreezed` |
| Dart 3.13+ primary constructors | `@freezed class X({required final int a}) with _$X;` (freezed 4) |

## References (load the one the task needs)

| Task | Read |
| --- | --- |
| Model syntax: classic classes, primary constructors, `._()`, asserts, defaults, `extends`, `@unfreezed`, collections, `copyWith`, deep copy, decorators | [models.md](references/models.md) |
| Unions, shared fields, `switch`, `@Implements` / `@With`, ejecting a case, legacy `when` / `map` | [unions.md](references/unions.md) |
| `fromJson` / `toJson`, `unionKey`, `@FreezedUnionValue`, `fallbackUnion`, converters, generics, `@JsonKey` | [json.md](references/json.md) |
| `@Freezed(...)` and `build.yaml` options, freezed_lint, migrating 2 → 3 → 4, build errors | [configuration-and-migration.md](references/configuration-and-migration.md) |
