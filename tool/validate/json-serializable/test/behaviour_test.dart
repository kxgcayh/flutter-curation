import 'package:flutter_test/flutter_test.dart';
import 'package:json_annotation/json_annotation.dart';
import 'package:json_serializable_skill_validation/converters__1.dart';
import 'package:json_serializable_skill_validation/generics__1.dart';
import 'package:json_serializable_skill_validation/shipment__1.dart';

void main() {
  Map<String, dynamic> payload() => {
    'id': 'S1',
    'status': 'future_status',
    'destination': {'city': 'Bandung'},
  };

  test('reads epoch seconds and excludes the assigned ID on output', () {
    final event = Event.fromJson({'starts_at': 1, 'id': 'abc'});
    expect(event.startsAt, DateTime.utc(1970, 1, 1, 0, 0, 1));
    expect(event.startsAt.isUtc, isTrue);
    expect(event.serverId, 'abc');
    expect(event.toJson(), {'starts_at': 1});
    expect(Event(DateTime.fromMillisecondsSinceEpoch(-1), null).toJson(), {
      'starts_at': -1,
    });
  });

  test('generic pages use the caller’s item codec in both directions', () {
    final json = {
      'items': [
        payload()
          ..['status'] = 'queued'
          ..['retry_count'] = 2,
      ],
    };
    final page = PagedResponse<Shipment>.fromJson(
      json,
      (item) => Shipment.fromJson(item as Map<String, dynamic>),
    );
    expect(page.items.single.status, ShipmentStatus.queued);
    expect(page.toJson((shipment) => shipment.toJson()), json);
  });

  test(
    'decodes an unknown status and encodes the nested destination as a map',
    () {
      final shipment = Shipment.fromJson(payload());

      expect(shipment.status, ShipmentStatus.unknown);
      expect(shipment.destination.city, 'Bandung');
      expect(shipment.toJson(), {
        'id': 'S1',
        'status': 'unknown',
        'destination': {'city': 'Bandung'},
        'retry_count': 0,
      });
    },
  );

  test(
    'defaults a missing or null retry count and preserves a supplied value',
    () {
      expect(Shipment.fromJson(payload()).retryCount, 0);
      expect(
        Shipment.fromJson(payload()..['retry_count'] = null).retryCount,
        0,
      );
      expect(Shipment.fromJson(payload()..['retry_count'] = 2).retryCount, 2);
    },
  );

  test('distinguishes a missing id from an explicit null', () {
    expect(
      () => Shipment.fromJson(payload()..remove('id')),
      throwsA(
        isA<CheckedFromJsonException>().having(
          (error) => error.innerError,
          'innerError',
          isA<MissingRequiredKeysException>(),
        ),
      ),
    );
    expect(
      () => Shipment.fromJson(payload()..['id'] = null),
      throwsA(
        isA<CheckedFromJsonException>().having(
          (error) => error.innerError,
          'innerError',
          isA<DisallowedNullValueException>(),
        ),
      ),
    );
  });
}
