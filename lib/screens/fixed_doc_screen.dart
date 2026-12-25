import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'package:http/http.dart' as http;
import 'dart:io';
import 'dart:convert';
import '../services/api_service.dart';

class FixedDocScreen extends StatefulWidget {
  final Map report;
  final String filePath;
  
  const FixedDocScreen({
    super.key, 
    required this.report, 
    required this.filePath
  });

  @override
  State<FixedDocScreen> createState() => _FixedDocScreenState();
}

class _FixedDocScreenState extends State<FixedDocScreen> {
  bool _isGenerating = false;

  Future<void> _generateFixedDoc() async {
    setState(() => _isGenerating = true);
    
    try {
      var request = http.MultipartRequest(
        'POST', 
        Uri.parse('${ApiConfig.baseUrl}/api/generate-fixed')
      );
      request.headers.addAll(ApiConfig.authHeaders);
      
      request.files.add(
        await http.MultipartFile.fromPath('file', widget.filePath)
      );
      
      String issuesJson = jsonEncode(widget.report['issues'] ?? []);
      request.fields['issues_json'] = issuesJson;
      
      var response = await request.send();
      
      if (response.statusCode == 200) {
        var bytes = await response.stream.toBytes();
        
        String? outputPath = await FilePicker.platform.saveFile(
          dialogTitle: 'Сохранить исправленный документ',
          fileName: 'fixed_' + widget.report['file_name'].toString() + '.docx',
          type: FileType.custom,
          allowedExtensions: ['docx'],
        );
        
        if (outputPath != null) {
          await File(outputPath).writeAsBytes(bytes);
          
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(
                content: Text('Исправленный документ сохранён!'),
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
    } finally {
      setState(() => _isGenerating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Автоматическое исправление'),
      ),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(
              Icons.description,
              size: 100,
              color: Colors.blue,
            ),
            const SizedBox(height: 24),
            const Text(
              'Сгенерировать исправленный документ?',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 12),
            Text(
              widget.report['file_name'] ?? 'Неизвестный файл',
              style: const TextStyle(fontSize: 16, color: Colors.grey),
            ),
            const SizedBox(height: 32),
            ElevatedButton.icon(
              onPressed: _isGenerating ? null : _generateFixedDoc,
              icon: _isGenerating 
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.download),
              label: Text(_isGenerating ? 'Генерация...' : 'Скачать исправленный DOCX'),
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.blue,
                padding: const EdgeInsets.symmetric(
                  horizontal: 32, 
                  vertical: 16
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
