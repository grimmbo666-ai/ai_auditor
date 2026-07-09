content = '''import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'dart:convert';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  bool _isAnalyzing = false;
  String? _fileName;
  String? _filePath;
  String? _error;

  Future<void> _selectFile() async {
    FilePickerResult? result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['docx', 'pdf', 'txt'],
    );

    if (result != null) {
      setState(() {
        _fileName = result.files.single.name;
        _filePath = result.files.single.path;
        _error = null;
      });
    }
  }

  Future<void> _analyzeFile() async {
    if (_filePath == null || _fileName == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Сначала выберите файл')),
      );
      return;
    }

    setState(() {
      _isAnalyzing = true;
      _error = null;
    });

    try {
      File file = File(_filePath!);

      var request = http.MultipartRequest(
        'POST',
        Uri.parse('http://localhost:8000/api/analyze'),
      );

      request.files.add(await http.MultipartFile.fromPath(
        'file',
        file.path,
      ));

      var response = await request.send();
      var responseData = await response.stream.bytesToString();
      var jsonData = jsonDecode(responseData);

      setState(() {
        _isAnalyzing = false;
      });

      if (mounted) {
        Navigator.push(
          context,
          MaterialPageRoute(
            builder: (context) => ReportScreen(report: jsonData),
          ),
        );
      }
    } catch (e) {
      setState(() {
        _error = 'Ошибка подключения к серверу';
        _isAnalyzing = false;
      });
    }
  }

  Future<void> _exportPdf() async {
    if (_filePath == null || _fileName == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Сначала выберите файл')),
      );
      return;
    }

    setState(() {
      _isAnalyzing = true;
    });

    try {
      var request = http.MultipartRequest(
        'POST',
        Uri.parse('http://localhost:8000/api/export-pdf'),
      );

      request.files.add(await http.MultipartFile.fromPath(
        'file',
        _filePath!,
      ));

      var response = await request.send();
      
      if (response.statusCode == 200) {
        String? outputPath = await FilePicker.platform.saveFile(
          dialogTitle: 'Сохранить отчёт',
          fileName: 'report.pdf',
          type: FileType.custom,
          allowedExtensions: ['pdf'],
        );

        if (outputPath != null) {
          final bytes = await response.stream.toBytes();
          final file = File(outputPath);
          await file.writeAsBytes(bytes);
          
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(
                content: Text('PDF отчёт сохранён!'),
                backgroundColor: Colors.green,
              ),
            );
          }
        }
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Ошибка: \$e')),
        );
      }
    } finally {
      setState(() {
        _isAnalyzing = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('AI Auditor ТЗ'),
        backgroundColor: Theme.of(context).colorScheme.inversePrimary,
      ),
      body: Center(
        child: Container(
          constraints: const BoxConstraints(maxWidth: 600),
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.file_present, size: 120),
              const SizedBox(height: 32),
              const Text(
                'AI Auditor Технических Заданий',
                style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 16),
              Text(
                'Загрузите ТЗ и получите отчёт о качестве',
                style: TextStyle(fontSize: 16, color: Colors.grey[600]),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 48),
              ElevatedButton.icon(
                onPressed: _isAnalyzing ? null : _selectFile,
                icon: const Icon(Icons.upload_file),
                label: Text(_fileName ?? 'Выбрать файл'),
              ),
              if (_fileName != null) ...[
                const SizedBox(height: 24),
                ElevatedButton.icon(
                  onPressed: _isAnalyzing ? null : _analyzeFile,
                  icon: _isAnalyzing
                      ? const SizedBox(
                          width: 20,
                          height: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.analytics),
                  label: Text(_isAnalyzing ? 'Анализ...' : 'Анализировать'),
                ),
                const SizedBox(height: 12),
                OutlinedButton.icon(
                  onPressed: _isAnalyzing ? null : _exportPdf,
                  icon: const Icon(Icons.picture_as_pdf),
                  label: const Text('Скачать PDF'),
                ),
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

  const ReportScreen({super.key, required this.report});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Отчёт')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    const Text('Оценка качества', style: TextStyle(fontSize: 20)),
                    const SizedBox(height: 8),
                    Text(
                      '\${report['quality_score'] ?? 0}/10',
                      style: const TextStyle(fontSize: 32, fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 16),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                      children: [
                        _buildStat('Всего', report['total_issues'] ?? 0, Colors.blue),
                        _buildStat('Критично', report['critical_count'] ?? 0, Colors.red),
                        _buildStat('Предупреждения', report['warning_count'] ?? 0, Colors.orange),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            const Text('Найденные проблемы', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            ...(report['issues'] as List?)?.map((issue) => Card(
                  child: ListTile(
                    leading: Icon(_getSeverityIcon(issue['severity']), color: _getSeverityColor(issue['severity'])),
                    title: Text(issue['description'] ?? ''),
                    subtitle: issue['suggestion'] != null ? Text('💡 \${issue['suggestion']}') : null,
                  ),
                )) ?? [],
          ],
        ),
      ),
    );
  }

  Widget _buildStat(String label, int value, Color color) {
    return Column(
      children: [
        Text('\$value', style: TextStyle(fontSize: 32, fontWeight: FontWeight.bold, color: color)),
        Text(label, style: TextStyle(color: Colors.grey[600])),
      ],
    );
  }

  IconData _getSeverityIcon(String? severity) {
    switch (severity) {
      case 'critical': return Icons.error;
      case 'warning': return Icons.warning;
      default: return Icons.info;
    }
  }

  Color _getSeverityColor(String? severity) {
    switch (severity) {
      case 'critical': return Colors.red;
      case 'warning': return Colors.orange;
      default: return Colors.blue;
    }
  }
}
'''

with open('lib/screens/home_screen.dart', 'w', encoding='utf-8') as f:
    f.write(content)

print('✅ Файл создан!')
