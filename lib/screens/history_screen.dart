import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'dart:convert';
import '../services/api_service.dart';

class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key});

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  List _reports = [];
  List _filteredReports = [];
  bool _isLoading = true;
  String _searchQuery = '';

  @override
  void initState() {
    super.initState();
    _loadHistory();
  }

  Future<void> _exportToExcel() async {
    try {
      var response = await http.get(Uri.parse('${ApiConfig.baseUrl}/api/history/export/excel'), headers: ApiConfig.authHeaders);
      if (response.statusCode == 200) {
        String? outputPath = await FilePicker.platform.saveFile(
          dialogTitle: 'Сохранить как',
          fileName: 'audit_history.xlsx',
          type: FileType.custom,
          allowedExtensions: ['xlsx'],
        );

        if (outputPath != null) {
          await File(outputPath).writeAsBytes(response.bodyBytes);
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(
                content: Text('Excel сохранён!'),
                backgroundColor: Colors.green,
              ),
            );
          }
        }
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Ошибка: ' + e.toString()),
            backgroundColor: Colors.red,
          ),
        );
      }
    }
  }

  Future<void> _loadHistory() async {
    setState(() => _isLoading = true);
    try {
      var response = await http.get(Uri.parse('${ApiConfig.baseUrl}/api/history'), headers: ApiConfig.authHeaders);
      if (response.statusCode == 200) {
        setState(() {
          _reports = jsonDecode(response.body);
          _filteredReports = _reports;
          _isLoading = false;
        });
      }
    } catch (e) {
      setState(() => _isLoading = false);
    }
  }

  void _filterReports(String query) {
    setState(() {
      _searchQuery = query;
      if (query.isEmpty) {
        _filteredReports = _reports;
      } else {
        _filteredReports = _reports.where((report) {
          String fileName = report['file_name'].toLowerCase();
          return fileName.contains(query.toLowerCase());
        }).toList();
      }
    });
  }

  Future<void> _deleteReport(int id) async {
    try {
      await http.delete(Uri.parse('${ApiConfig.baseUrl}/api/history/' + id.toString()), headers: ApiConfig.authHeaders);
      _loadHistory();
    } catch (e) {
      print('Ошибка: ' + e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('История проверок'),
        actions: [
          IconButton(
            icon: const Icon(Icons.file_download),
            onPressed: _exportToExcel,
            tooltip: 'Экспорт в Excel',
          ),
          IconButton(icon: const Icon(Icons.refresh), onPressed: _loadHistory),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: TextField(
              decoration: InputDecoration(
                hintText: 'Поиск по имени файла...',
                prefixIcon: const Icon(Icons.search),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(12),
                ),
              ),
              
              onChanged: _filterReports,
            ),
          ),
          Expanded(
            child: _isLoading
                ? const Center(child: CircularProgressIndicator())
                : _filteredReports.isEmpty
                    ? Center(
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Icon(Icons.search_off, size: 64, color: Colors.grey[400]),
                            const SizedBox(height: 16),
                            Text(
                              _searchQuery.isEmpty ? 'Нет проверок' : 'Ничего не найдено',
                              style: TextStyle(fontSize: 16, color: Colors.grey[600]),
                            ),
                          ],
                        ),
                      )
                    : ListView.builder(
                        itemCount: _filteredReports.length,
                        itemBuilder: (context, index) {
                          var report = _filteredReports[index];
                          return Card(
                            margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                            child: ListTile(
                              leading: CircleAvatar(
                                backgroundColor: _getScoreColor(report['quality_score'] is num ? report['quality_score'] : 0),
                                child: Text(
                                  report['quality_score'].toString(),
                                  style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
                                ),
                              ),
                              title: Text(report['file_name']),
                              subtitle: Text(
                                (report['total_issues'] ?? 0).toString() + ' проблем · ' + _formatDate(report['created_at']),
                              ),
                              trailing: IconButton(
                                icon: const Icon(Icons.delete, color: Colors.red),
                                onPressed: () => _deleteReport(report['id']),
                              ),
                              onTap: () {
                                Navigator.push(
                                  context,
                                  MaterialPageRoute(
                                    builder: (context) => ReportDetailScreen(report: report),
                                  ),
                                );
                              },
                            ),
                          );
                        },
                      ),
          ),
        ],
      ),
    );
  }

  Color _getScoreColor(num score) {
    if (score >= 8) return Colors.green;
    if (score >= 5) return Colors.orange;
    return Colors.red;
  }

  String _formatDate(String dateStr) {
    try {
      var date = DateTime.parse(dateStr);
      return date.day.toString() + '.' + date.month.toString() + '.' + date.year.toString();
    } catch (e) {
      return dateStr;
    }
  }
}

class ReportDetailScreen extends StatelessWidget {
  final Map report;
  const ReportDetailScreen({super.key, required this.report});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(report['file_name'])),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(children: [
              Text('Оценка: ' + report['quality_score'].toString() + '/10',
                  style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
              const SizedBox(height: 16),
              Row(mainAxisAlignment: MainAxisAlignment.spaceEvenly, children: [
                _stat('Всего', report['total_issues'] ?? 0, Colors.blue),
              ]),
            ]))),
            const SizedBox(height: 16),
            const Text('Проблемы:', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            const SizedBox(height: 8),
            if (report['issues'] != null && (report['issues'] as List).isNotEmpty)
              ...(report['issues'] as List).map((i) => Card(child: ListTile(
                leading: Icon(_getIcon(i['severity']), color: _getColor(i['severity'])),
                title: Text(i['description'] ?? ''),
                subtitle: i['suggestion'] != null ? Text(i['suggestion']) : null,
              )))
            else
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    children: [
                      Icon(Icons.info_outline, size: 48, color: Colors.blue),
                      const SizedBox(height: 8),
                      const Text(
                        'Детальная информация недоступна',
                        style: TextStyle(fontSize: 14, color: Colors.grey),
                      ),
                      const SizedBox(height: 4),
                      const Text(
                        'Загрузите файл заново для полного отчёта',
                        style: TextStyle(fontSize: 12, color: Colors.grey),
                      ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _stat(String label, int value, Color color) =>
      Column(children: [Text(value.toString(), style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold, color: color)), Text(label)]);

  IconData _getIcon(String? severity) {
    if (severity == 'critical') return Icons.error;
    if (severity == 'warning') return Icons.warning;
    return Icons.info;
  }

  Color _getColor(String? severity) {
    if (severity == 'critical') return Colors.red;
    if (severity == 'warning') return Colors.orange;
    return Colors.blue;
  }
}


