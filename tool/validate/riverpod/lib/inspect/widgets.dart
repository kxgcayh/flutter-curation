// Cases for skills/riverpod/scripts/inspect_project.py (check_inspect_project.py).
// A line ending in `// expect: <rule>` must be reported with that rule;
// every other line must not be reported.
import 'package:flutter/widgets.dart';
import 'package:hooks_riverpod/hooks_riverpod.dart';

final countProvider = NotifierProvider<Counter, int>(Counter.new);

class Counter extends Notifier<int> {
  @override
  int build() => 0;

  void increment() => state++;
}

final labelProvider = Provider<String>((ref) => 'label');

class ReadInBuild extends ConsumerWidget {
  const ReadInBuild({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final label = ref.read(labelProvider); // expect: read-in-build
    final counter = ref.read(countProvider.notifier); // expect: read-notifier-in-build
    if (label.isEmpty) {
      ref.read(countProvider); // expect: read-in-build
    }
    return GestureDetector(onTap: counter.increment, child: Text(label));
  }
}

class ReadInCallbacks extends ConsumerWidget {
  const ReadInCallbacks({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final count = ref.watch(countProvider);
    void reset() {
      ref.read(countProvider.notifier).increment();
    }

    return Column(
      children: [
        GestureDetector(
          onTap: () => ref.read(countProvider.notifier).increment(),
          child: Text('$count'),
        ),
        GestureDetector(
          onTap: () {
            if (ref.read(countProvider) > 3) reset();
          },
          child: const Text('reset'),
        ),
      ],
    );
  }
}

class ArrowBuild extends HookConsumerWidget {
  const ArrowBuild({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) =>
      Text(ref.read(labelProvider)); // expect: read-in-build
}

class StatefulRead extends ConsumerStatefulWidget {
  const StatefulRead({super.key});

  @override
  ConsumerState<StatefulRead> createState() => _StatefulReadState();
}

class _StatefulReadState extends ConsumerState<StatefulRead> {
  @override
  Widget build(BuildContext context) {
    final label = switch (ref.watch(countProvider)) {
      0 => ref.read(labelProvider), // expect: read-in-build
      _ => 'many',
    };
    return GestureDetector(
      onTap: () async {
        await Future<void>.delayed(Duration.zero);
        if (!context.mounted) return;
        ref.read(countProvider.notifier).increment();
      },
      child: Text(label),
    );
  }

  String helper() => ref.read(labelProvider);
}
