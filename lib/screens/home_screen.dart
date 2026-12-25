import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'dart:io';
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'statistics_screen.dart';
import 'history_screen.dart';
import 'gost_check_screen.dart';
import 'diff_screen.dart';
import 'improve_screen.dart';
import 'pdf_export_screen.dart';
import 'fixed_doc_screen.dart';
import 'analysis_screen.dart';
import '../services/api_service.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  String? _fileName;
  String? _filePath;
  bool _isAnalyzing = false;
  Map? _lastReport;

  Future<void> _selectFile() async {
    try {
      FilePickerResult? result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['docx', 'pdf', 'txt'],
      );
      if (result != null) {
        setState(() {
          _fileName = result.files.single.name;
          _filePath = result.files.single.path;
        });
        await _analyzeFile();
      }
    } catch (e) {
      print('Error: ' + e.toString());
      if (mounted) {
        showDialog(
          context: context,
          builder: (context) => AlertDialog(
            title: const Text('Ошибка'),
            content: Text(e.toString()),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(context),
                child: const Text('OK'),
              ),
            ],
          ),
        );
      }
    }
  }

  Future<void> _analyzeFile() async {
    if (_filePath == null) return;
    setState(() => _isAnalyzing = true);
    try {
      var request = http.MultipartRequest('POST', Uri.parse('${ApiConfig.baseUrl}/api/analyze'));
      request.headers.addAll(ApiConfig.authHeaders);
      request.files.add(await http.MultipartFile.fromPath('file', _filePath!));
      var response = await request.send();
      var responseData = await response.stream.toBytes();
      var jsonData = jsonDecode(utf8.decode(responseData));
      print('[HOME] jsonData keys: ' + jsonData.keys.toString());
      print('[HOME] issues: ' + jsonData['issues'].toString());
      setState(() {
        _lastReport = jsonData;
        _isAnalyzing = false;
      });
      if (mounted) {
        Navigator.push(
          context,
          MaterialPageRoute(builder: (context) => ReportScreen(report: jsonData, filePath: _filePath!)),
        );
      }
    } catch (e) {
      setState(() => _isAnalyzing = false);
      if (mounted) {
        showDialog(
          context: context,
          builder: (context) => AlertDialog(
            title: const Text('Ошибка анализа'),
            content: Text(e.toString()),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(context),
                child: const Text('OK'),
              ),
            ],
          ),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('AI Auditor'),
        actions: [
          IconButton(icon: const Icon(Icons.bar_chart), onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (context) => const StatisticsScreen()))),
          IconButton(icon: const Icon(Icons.compare_arrows), onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (context) => const DiffScreen()))),
          IconButton(icon: const Icon(Icons.gavel), onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (context) => const GostCheckScreen()))),
          IconButton(icon: const Icon(Icons.history), onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (context) => const HistoryScreen()))),
        ],
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.description, size: 100, color: Colors.blue),
              const SizedBox(height: 20),
              const Text('AI Auditor', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold)),
              const SizedBox(height: 10),
              const Text('Анализ качества технических заданий', style: TextStyle(fontSize: 16, color: Colors.grey)),
              const SizedBox(height: 50),
              ElevatedButton.icon(
                onPressed: _isAnalyzing ? null : _selectFile,
                icon: const Icon(Icons.upload_file),
                label: Text(_fileName ?? 'Выбрать файл ТЗ'),
                style: ElevatedButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 30, vertical: 15)),
              ),
              if (_isAnalyzing) ...[
                const SizedBox(height: 30),
                const CircularProgressIndicator(),
                const SizedBox(height: 10),
                const Text('Анализирую документ...'),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class ReportScreen extends StatelessWidget {
  final Map report;
  final String filePath;
  const ReportScreen({super.key, required this.report, required this.filePath});

  @override
  Widget build(BuildContext context) {
    final rawScore = report['quality_score'];
    double score = rawScore is num ? rawScore.toDouble() : 0.0;
    Color scoreColor = score >= 8 ? Colors.green : score >= 5 ? Colors.orange : Colors.red;
    List issues = report['issues'] != null ? List.from(report['issues']) : [];
    
    return Scaffold(
      appBar: AppBar(
        title: Text(report['file_name'] ?? 'Отчёт'),
        leading: IconButton(icon: const Icon(Icons.arrow_back), onPressed: () => Navigator.pop(context)),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Card(child: Padding(padding: const EdgeInsets.all(20), child: Column(children: [
              const Text('Оценка качества ТЗ', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
              const SizedBox(height: 10),
              Text(score.toStringAsFixed(1) + '/10', style: TextStyle(fontSize: 64, fontWeight: FontWeight.bold, color: scoreColor)),
              const SizedBox(height: 10),
              Text(score >= 8 ? 'Хорошее качество' : score >= 5 ? 'Требует доработки' : 'Низкое качество', style: TextStyle(fontSize: 16, color: scoreColor, fontWeight: FontWeight.bold)),
            ]))),
            const SizedBox(height: 20),
            Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Статистика', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
              const SizedBox(height: 10),
              Text('Файл: ' + (report['file_name'] ?? 'Неизвестно')),
              const SizedBox(height: 5),
              Text('Найдено проблем: ' + issues.length.toString()),
            ]))),
            const SizedBox(height: 20),
            if (issues.isNotEmpty)
              ElevatedButton.icon(
                onPressed: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (context) => ImproveScreen(
                        report: report,
                        filePath: filePath,
                      ),
                    ),
                  );
                },
                icon: const Icon(Icons.auto_fix_high),
                label: const Text('Исправить автоматически'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: Colors.green,
                  padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
                ),
              ),
            
                    const SizedBox(height: 12),
          ElevatedButton.icon(
            onPressed: () {
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (context) => FixedDocScreen(
                    report: report,
                    filePath: filePath,
                  ),
                ),
              );
            },
            icon: const Icon(Icons.description),
            label: const Text('Скачать исправленный DOCX'),
            style: ElevatedButton.styleFrom(
              backgroundColor: Colors.blue,
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
            ),
          ),
          const SizedBox(height: 12),
          ElevatedButton.icon(
            onPressed: () {
              Navigator.push(
                context,
                MaterialPageRoute(
                  builder: (context) => PdfExportScreen(
                    report: report,
                    filePath: filePath,
                  ),
                ),
              );
            },
            icon: const Icon(Icons.picture_as_pdf),
            label: const Text('Скачать PDF'),
            style: ElevatedButton.styleFrom(
              backgroundColor: Colors.red,
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
            ),
          ),
          const SizedBox(height: 20),
          const Text('Проблемы и рекомендации:', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
            const SizedBox(height: 10),
            if (issues.isEmpty) const Card(child: Padding(padding: EdgeInsets.all(20), child: Text('Проблем не найдено! Отличная работа!')))
            else ...issues.map((issue) => Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Icon(issue['severity'] == 'critical' ? Icons.error : issue['severity'] == 'warning' ? Icons.warning : Icons.info, color: issue['severity'] == 'critical' ? Colors.red : issue['severity'] == 'warning' ? Colors.orange : Colors.blue),
                const SizedBox(width: 8),
                Expanded(child: Text(issue['description'] ?? '', style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14))),
              ]),
              if (issue['suggestion'] != null) ...[
                const SizedBox(height: 8),
                Container(padding: const EdgeInsets.all(8), decoration: BoxDecoration(color: Colors.blue.shade50, borderRadius: BorderRadius.circular(4)), child: Text('Рекомендация: ' + issue['suggestion'], style: const TextStyle(fontSize: 13))),
              ],
            ])))),
          ],
        ),
      ),
    );
  }
}








