// Cases for skills/riverpod/scripts/inspect_project.py; see widgets.dart.
import 'package:flutter_riverpod/flutter_riverpod.dart';

final tokenProvider = Provider<String>((ref) => 'token');

final headerProvider = Provider<String>((ref) {
  final token = ref.read(tokenProvider); // expect: read-in-provider
  return 'Bearer $token';
});

final greetingProvider = FutureProvider.autoDispose<String>(
  (ref) async => ref.read(tokenProvider), // expect: read-in-provider
);

final callbackProvider = Provider<String Function()>((ref) {
  return () => ref.read(tokenProvider);
});

final itemProvider = FutureProvider.family<String, int>((ref, id) async { // expect: family-without-autodispose
  return '${ref.watch(tokenProvider)}$id';
});

final labelByIdProvider = Provider.family<String, int>((ref, id) => '$id'); // expect: family-without-autodispose

final disposedItemProvider = FutureProvider.autoDispose.family<String, int>(
  (ref, id) async => '$id',
);

final flaggedItemProvider = Provider.family<String, int>(
  (ref, id) => '$id',
  isAutoDispose: true,
);

class Session extends Notifier<String> {
  @override
  String build() {
    final token = ref.read(tokenProvider); // expect: read-in-provider
    ref.listen(tokenProvider, (_, next) => state = next);
    return token;
  }

  void refresh() => state = ref.read(tokenProvider);
}

final sessionProvider = NotifierProvider<Session, String>(Session.new);

class VideoDetail extends AsyncNotifier<String> {
  VideoDetail(this.id);

  final String id;

  @override
  Future<String> build() async => '${ref.watch(tokenProvider)}$id';
}

final videoDetailProvider = AsyncNotifierProvider.family<VideoDetail, String, String>(VideoDetail.new); // expect: family-without-autodispose

final disposedVideoDetailProvider =
    AsyncNotifierProvider.autoDispose.family<VideoDetail, String, String>(VideoDetail.new);
