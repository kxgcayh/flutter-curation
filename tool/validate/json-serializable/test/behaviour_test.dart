import 'package:flutter_test/flutter_test.dart';
import 'package:json_annotation/json_annotation.dart';
import 'package:json_serializable_skill_validation/shipment__1.dart';

void main() {
  Map<String, dynamic> payload() => {
    'id': 'S1',
    'status': 'future_status',
    'destination': {'city': 'Bandung'},
  };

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
