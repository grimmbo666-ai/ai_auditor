import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'dart:convert';
import '../services/api_service.dart';

class GostCheckScreen extends StatefulWidget {
  const GostCheckScreen({super.key});

  @override
  State<GostCheckScreen> createState() => _GostCheckScreenState();
}

class _GostCheckScreenState extends State<GostCheckScreen> {
  String? _fileName;
  String? _filePath;
  bool _isChecking = false;
  String _selectedGost = '19.201';
  Map? _result;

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
          _result = null;
        });
      }
    } catch (e) {
      print('Ошибка: ' + e.toString());
    }
  }

  Future<void> _checkGost() async {
    if (_filePath == null) return;
    
    setState(() {
      _isChecking = true;
      _result = null;
    });
    
    try {
      var request = http.MultipartRequest(
        'POST',
        Uri.parse('${ApiConfig.baseUrl}/api/check-gost?gost_type=' + _selectedGost),
      );
      request.headers.addAll(ApiConfig.authHeaders);
      request.files.add(await http.MultipartFile.fromPath('file', _filePath!));
      
      var response = await request.send();
      var jsonData = jsonDecode(await response.stream.bytesToString());
      
      setState(() {
        _result = jsonData;
        _isChecking = false;
      });
    } catch (e) {
      setState(() => _isChecking = false);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Ошибка: ' + e.toString())),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(leading: IconButton(icon: const Icon(Icons.arrow_back), onPressed: () => Navigator.pop(context)),title: const Text('Проверка по ГОСТ')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Выберите стандарт ГОСТ', 
                      style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                    const SizedBox(height: 16),
                    Row(
                      children: [
                        Expanded(
                          child: RadioListTile<String>(
                            title: const Text('ГОСТ 19.201-78'),
                            subtitle: const Text('Технические задания'),
                            value: '19.201',
                            groupValue: _selectedGost,
                            onChanged: (value) => setState(() => _selectedGost = value!),
                          ),
                        ),
                        Expanded(
                          child: RadioListTile<String>(
                            title: const Text('ГОСТ 34.602-89'),
                            subtitle: const Text('ТЗ на создание АС'),
                            value: '34.602',
                            groupValue: _selectedGost,
                            onChanged: (value) => setState(() => _selectedGost = value!),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  children: [
                    ElevatedButton.icon(
                      onPressed: _selectFile,
                      icon: const Icon(Icons.upload_file),
                      label: Text(_fileName ?? 'Выбрать файл ТЗ'),
                    ),
                    const SizedBox(height: 16),
                    if (_fileName != null)
                      ElevatedButton.icon(
                        onPressed: _isChecking ? null : _checkGost,
                        icon: _isChecking 
                            ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
                            : const Icon(Icons.check_circle),
                        label: Text(_isChecking ? 'Проверка...' : 'Проверить по ГОСТ'),
                      ),
                  ],
                ),
              ),
            ),
            if (_result != null) ...[
              const SizedBox(height: 16),
              _buildResultCard(),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildResultCard() {
    final result = _result!;
    double score = (result['compliance_score'] ?? 0).toDouble();
    Color scoreColor = score >= 80 ? Colors.green : score >= 50 ? Colors.orange : Colors.red;
    
    int foundCount = result['found_sections'] ?? 0;
    int missingCount = result['missing_sections'] ?? 0;
    List issues = result['issues'] != null ? List.from(result['issues']) : [];
    
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              children: [
                Text('Соответствие ГОСТ', 
                  style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold, color: scoreColor)),
                const SizedBox(height: 8),
                Text(score.toString() + '%', 
                  style: TextStyle(fontSize: 48, fontWeight: FontWeight.bold, color: scoreColor)),
                const SizedBox(height: 16),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                  children: [
                    _stat('Разделов найдено', foundCount, Colors.green),
                    _stat('Разделов отсутствует', missingCount, Colors.red),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        const Text('Проблемы:', 
          style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
        const SizedBox(height: 8),
        if (issues.isEmpty)
          const Card(child: Padding(
            padding: EdgeInsets.all(16),
            child: Text('Проблем не найдено! ✅'),
          )),
        ...issues.map((issue) => 
          Card(child: ListTile(
            leading: Icon(
              issue['severity'] == 'critical' ? Icons.error : 
              issue['severity'] == 'warning' ? Icons.warning : Icons.info,
              color: issue['severity'] == 'critical' ? Colors.red : 
                     issue['severity'] == 'warning' ? Colors.orange : Colors.blue,
            ),
            title: Text(issue['description'] ?? ''),
            subtitle: issue['suggestion'] != null ? Text(issue['suggestion']) : null,
          ))
        ),
      ],
    );
  }

  Widget _stat(String label, int value, Color color) => 
    Column(children: [
      Text(value.toString(), style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold, color: color)), 
      Text(label)
    ]);
}
