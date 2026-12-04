// Cases for skills/riverpod/scripts/inspect_project.py; see widgets.dart.
import 'package:riverpod_annotation/riverpod_annotation.dart';

import 'providers_manual.dart';

part 'providers_codegen.g.dart';

@riverpod
String bearer(Ref ref) {
  return ref.read(tokenProvider); // expect: read-in-provider
}

@riverpod
Future<String> detail(Ref ref, int id) async => '${ref.watch(tokenProvider)}$id';

@Riverpod(keepAlive: true)
class Profile extends _$Profile {
  @override
  String build(int id) {
    final token = ref.read(tokenProvider); // expect: read-in-provider
    return '$token$id';
  }

  void rename(String name) => state = name;
}
