import 'dart:io';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'screens/dashboard_screen.dart';

// Автоматический запуск backend
Future<void> startBackendIfNeeded() async {
  try {
    final response = await http.get(Uri.parse('http://localhost:8000/api/health'));
    if (response.statusCode == 200) {
      print('[STARTUP] Backend already running');
      return;
    }
  } catch (e) {
    print('[STARTUP] Backend not running, attempting to start...');
    try {
      final exePath = Platform.resolvedExecutable;
      final dir = Directory(exePath).parent.path;
      final backendPath = '$dir/backend/backend.exe';
      
      final backendFile = File(backendPath);
      if (await backendFile.exists()) {
        await Process.start(backendPath, [], runInShell: true);
        print('[STARTUP] Backend started');
        await Future.delayed(const Duration(seconds: 3));
      } else {
        print('[STARTUP] backend.exe not found');
      }
    } catch (e) {
      print('[STARTUP] Failed to auto-start backend: ${e.toString()}');
    }
  }
}

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await startBackendIfNeeded();
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'AI Auditor',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.blue),
        useMaterial3: true,
      ),
      home: const DashboardScreen(),
    );
  }
}

