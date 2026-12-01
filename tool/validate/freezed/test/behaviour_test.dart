// Runtime checks for behaviour the skill states, against the extracted fixtures.
import 'package:flutter_test/flutter_test.dart';
import 'package:freezed_skill_validation/SKILL__1.dart' as minimal;
import 'package:freezed_skill_validation/json__2.dart' as order;
import 'package:freezed_skill_validation/json__3.dart' as event;
import 'package:freezed_skill_validation/json__4.dart' as page;
import 'package:freezed_skill_validation/models__8.dart' as draft;
import 'package:freezed_skill_validation/models__10.dart' as company;
import 'package:freezed_skill_validation/unions__1.dart' as load;

void main() {
  test('copyWith(null) clears, omitted keeps, == compares values', () {
    final p = minimal.Person(name: 'Ada', age: 36);
    expect(p.copyWith(age: null).age, isNull);
    expect(p.copyWith(name: 'B').age, 36);
    expect(p, minimal.Person(name: 'Ada', age: 36));
    expect(p.toJson(), {'name': 'Ada', 'age': 36, 'tags': <String>[]});
  });

  test('@freezed collections are unmodifiable', () {
    final p = minimal.Person(name: 'Ada', tags: ['x']);
    expect(() => p.tags.add('y'), throwsUnsupportedError);
  });

  test('@unfreezed has identity equality and mutable fields', () {
    final a = draft.Draft(title: 't', lines: ['a']);
    draft.edit(a);
    expect(a.title, 'Renamed');
    expect(a, isNot(draft.Draft(title: 'Renamed', lines: ['a', 'more'])));
  });

  test('deep copy', () {
    final c = company.Company(
      name: 'G',
      director: company.Director(name: 'D', assistant: company.Assistant(name: 'A')),
    );
    final r = company.rename(c);
    expect(r.director.name, 'Larry');
    expect(r.director.assistant!.name, 'John');
  });

  test('union JSON: key, case conversion, FreezedUnionValue, fallback', () {
    expect(event.Event.signedIn('u1').toJson(), {'type': 'signed_in', 'userId': 'u1'});
    expect(event.Event.fromJson({'type': 'logout'}), isA<event.SignedOut>());
    expect(event.Event.fromJson({'type': 'brand_new'}), isA<event.UnknownEvent>());
  });

  test('explicitToJson writes nested maps', () {
    final json = order.Order('o1', [order.Line('sku', 2)]).toJson();
    expect((json['lines'] as List).first, isA<Map<String, dynamic>>());
  });

  test('genericArgumentFactories', () {
    final p = page.parseNames({'items': ['a', 'b'], 'total': 2});
    expect(p.items, ['a', 'b']);
    expect(p.toJson((name) => name), {'items': ['a', 'b'], 'total': 2});
  });

  test('switch over a sealed union', () {
    expect(load.describe(const load.LoadState.data(['a'])), '1 items');
    expect(load.describe(const load.LoadState.error('x', retryable: true)), 'x (tap to retry)');
  });
}
