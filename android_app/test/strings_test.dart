import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:nexora/core/strings.dart';

void main() {
  test('Persian and Dari define every English key', () {
    for (final lang in ['fa', 'prs']) {
      for (final k in kStrings['en']!.keys) {
        expect(kStrings[lang]!.containsKey(k), isTrue, reason: '$lang is missing "$k"');
      }
    }
  });

  test('placeholders are preserved in every language', () {
    final re = RegExp(r'\{(\w+)\}');
    for (final k in kStrings['en']!.keys) {
      final want = re.allMatches(kStrings['en']![k]!).map((m) => m.group(1)).toSet();
      for (final lang in ['fa', 'prs']) {
        expect(re.allMatches(kStrings[lang]![k]!).map((m) => m.group(1)).toSet(), want, reason: '$lang "$k"');
      }
    }
  });

  testWidgets('Dari (prs) renders right-to-left and resolves strings', (t) async {
    late BuildContext ctx;
    await t.pumpWidget(MaterialApp(locale: const Locale('prs'), supportedLocales: supportedLocales, localizationsDelegates: appDelegates,
        home: Builder(builder: (c) { ctx = c; return const SizedBox(); })));
    expect(Directionality.of(ctx), TextDirection.rtl);
    expect(ctx.tr('privacy'), kStrings['prs']!['privacy']);
  });

  testWidgets('English renders left-to-right', (t) async {
    late BuildContext ctx;
    await t.pumpWidget(MaterialApp(locale: const Locale('en'), supportedLocales: supportedLocales, localizationsDelegates: appDelegates,
        home: Builder(builder: (c) { ctx = c; return const SizedBox(); })));
    expect(Directionality.of(ctx), TextDirection.ltr);
    expect(ctx.tr('welcome_user', {'name': 'Ali'}), 'Welcome, Ali');
  });
}
