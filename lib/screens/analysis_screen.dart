import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:file_picker/file_picker.dart';
import 'dart:convert';
import 'dart:io';
import '../services/api_service.dart';

class AnalysisScreen extends StatefulWidget {
  const AnalysisScreen({super.key});

  @override
  State<AnalysisScreen> createState() => _AnalysisScreenState();
}

class _AnalysisScreenState extends State<AnalysisScreen> {
  bool _isLoading = false;
  Map<String, dynamic>? _analysisData;
  String? _fileName;

  Future<void> _selectAndAnalyze() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['docx', 'pdf', 'txt'],
      );

      if (result != null) {
        setState(() {
          _fileName = result.files.single.name;
        });
        await _analyzeFile(result.files.single.path!);
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Ошибка: ' + e.toString())),
        );
      }
    }
  }

  Future<void> _analyzeFile(String filePath) async {
    setState(() => _isLoading = true);

    try {
      final file = File(filePath);
      final fileBytes = await file.readAsBytes();
      
      var request = http.MultipartRequest(
        'POST',
        Uri.parse('${ApiConfig.baseUrl}/api/analysis/full_from_file'),
      );
      request.headers.addAll(ApiConfig.authHeaders);
      
      request.files.add(
        http.MultipartFile.fromBytes(
          'file',
          fileBytes,
          filename: _fileName,
        ),
      );
      
      var response = await request.send();
      var responseData = await response.stream.toBytes();
      var responseString = utf8.decode(responseData, allowMalformed: true);
      
      if (response.statusCode == 200) {
        setState(() {
          _analysisData = jsonDecode(responseString);
        });
        print('✅ Анализ успешен!');
      } else {
        print('❌ Ошибка сервера: $responseString');
        throw Exception('Ошибка сервера ($response.statusCode): $responseString');
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Ошибка анализа: ' + e.toString())),
        );
      }
    } finally {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Комплексный анализ'),
        backgroundColor: Theme.of(context).colorScheme.inversePrimary,
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(16.0),
            child: ElevatedButton.icon(
              onPressed: _isLoading ? null : _selectAndAnalyze,
              icon: _isLoading 
                  ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
                  : const Icon(Icons.folder_open),
              label: Text(_isLoading ? 'Анализ...' : (_fileName != null ? 'Проанализировать $_fileName' : 'Выбрать файл ТЗ')),
              style: ElevatedButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 16)),
            ),
          ),
          Expanded(child: _buildResults()),
        ],
      ),
    );
  }

  Widget _buildResults() {
    if (_analysisData == null) {
      return const Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.analytics_outlined, size: 64, color: Colors.grey),
            SizedBox(height: 16),
            Text('Выберите файл ТЗ для анализа', style: TextStyle(fontSize: 16, color: Colors.grey)),
          ],
        ),
      );
    }

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        _buildTraceabilityCard(),
        _buildTestsCard(),
        _buildRisksCard(),
      ],
    );
  }

  Widget _buildTraceabilityCard() {
    final stats = _analysisData?['traceability']?['statistics'] ?? {};
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [Icon(Icons.assessment, color: Colors.blue), const SizedBox(width: 8), const Text('Матрица трассировки', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold))]),
            const SizedBox(height: 16),
            _buildStatRow('Всего требований', (stats['total_requirements'] ?? 0).toString()),
            _buildStatRow('Связанных', (stats['connected_requirements'] ?? 0).toString()),
            _buildStatRow('Покрытие', ((stats['coverage_percent'] ?? 0).toString() + '%')),
          ],
        ),
      ),
    );
  }

  Widget _buildTestsCard() {
    final coverage = _analysisData?['tests']?['coverage'] ?? {};
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [Icon(Icons.check_circle, color: Colors.green), const SizedBox(width: 8), const Text('Генерация тестов', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold))]),
            const SizedBox(height: 16),
            _buildStatRow('Тестируемых', (coverage['testable_requirements'] ?? 0).toString()),
            _buildStatRow('Тестов', (coverage['generated_tests'] ?? 0).toString()),
            _buildStatRow('Тестируемость', ((coverage['testability_percent'] ?? 0).toString() + '%')),
          ],
        ),
      ),
    );
  }

  Widget _buildRisksCard() {
    final summary = _analysisData?['risks']?['summary'] ?? {};
    final riskLevel = summary['risk_level'] ?? 'unknown';
    final color = _getRiskColor(riskLevel);
    
    return Card(
      margin: const EdgeInsets.only(bottom: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [Icon(Icons.warning_amber, color: Colors.red), const SizedBox(width: 8), const Text('Анализ рисков', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold))]),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(color: color.withOpacity(0.1), borderRadius: BorderRadius.circular(8), border: Border.all(color: color, width: 2)),
              child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                const Text('Уровень риска:', style: TextStyle(fontWeight: FontWeight.bold)),
                Text(riskLevel.toUpperCase(), style: TextStyle(fontWeight: FontWeight.bold, color: color, fontSize: 16)),
              ]),
            ),
            const SizedBox(height: 12),
            _buildStatRow('Всего', (summary['total_risks'] ?? 0).toString()),
            _buildStatRow('Высоких', (summary['high_risks'] ?? 0).toString(), color: Colors.red),
            _buildStatRow('Средних', (summary['medium_risks'] ?? 0).toString(), color: Colors.orange),
            _buildStatRow('Низких', (summary['low_risks'] ?? 0).toString(), color: Colors.green),
          ],
        ),
      ),
    );
  }

  Widget _buildStatRow(String label, String value, {Color? color}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
        Text(label, style: TextStyle(color: Colors.grey.shade700)),
        Text(value, style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16, color: color)),
      ]),
    );
  }

  Color _getRiskColor(String level) {
    switch (level.toLowerCase()) {
      case 'critical': return Colors.red;
      case 'high': return Colors.deepOrange;
      case 'medium': return Colors.orange;
      default: return Colors.green;
    }
  }
}

