import 'package:flutter/material.dart';
const navy = Color(0xFF0A1128), navy2 = Color(0xFF111B3A), blue = Color(0xFF2F6BFF), cyan = Color(0xFF22D3EE);
const danger = Color(0xFFEF4565), success = Color(0xFF22C55E);
final nexoraTheme = ThemeData(
  useMaterial3: true, brightness: Brightness.dark, scaffoldBackgroundColor: navy,
  colorScheme: const ColorScheme.dark(primary: blue, secondary: cyan, surface: navy2, error: danger),
  appBarTheme: const AppBarTheme(backgroundColor: Colors.transparent, elevation: 0, centerTitle: true),
  navigationBarTheme: const NavigationBarThemeData(backgroundColor: navy2, indicatorColor: Color(0x332F6BFF)),
  inputDecorationTheme: InputDecorationTheme(filled: true, fillColor: navy2,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide.none)),
  filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(52),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)))),
);
