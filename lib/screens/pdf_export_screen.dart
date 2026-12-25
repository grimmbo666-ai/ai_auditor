import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'package:http/http.dart' as http;
import 'dart:io';
import 'dart:convert';
import '../services/api_service.dart';

class PdfExportScreen extends StatefulWidget {
  final Map report;
  final String filePath;
  
  const PdfExportScreen({
    super.key, 
    required this.report, 
    required this.filePath
  });

  @override
  State<PdfExportScreen> createState() => _PdfExportScreenState();
}

class _PdfExportScreenState extends State<PdfExportScreen> {
  bool _isGenerating = false;

  Future<void> _generatePdf() async {
    setState(() => _isGenerating = true);
    
    try {
      var request = http.MultipartRequest(
        'POST', 
        Uri.parse('${ApiConfig.baseUrl}/api/export-pdf')
      );
      request.headers.addAll(ApiConfig.authHeaders);
      
      request.files.add(
        await http.MultipartFile.fromPath('file', widget.filePath)
      );
      
      var response = await request.send();
      
      if (response.statusCode == 200) {
        var bytes = await response.stream.toBytes();
        
        String? outputPath = await FilePicker.platform.saveFile(
          dialogTitle: 'Сохранить PDF отчёт',
          fileName: 'report_${widget.report['file_name']}.pdf',
          type: FileType.custom,
          allowedExtensions: ['pdf'],
        );
        
        if (outputPath != null) {
          await File(outputPath).writeAsBytes(bytes);
          
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(
                content: Text('✅ PDF отчёт сохранён!'),
                backgroundColor: Colors.green,
              ),
            );
          }
        }
      } else {
        throw Exception('Ошибка сервера: ${response.statusCode}');
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('❌ Ошибка: ${e.toString()}'),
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
        title: const Text('Экспорт в PDF'),
      ),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(
              Icons.picture_as_pdf,
              size: 100,
              color: Colors.red,
            ),
            const SizedBox(height: 24),
            const Text(
              'Сгенерировать PDF отчёт?',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 12),
            Text(
              widget.report['file_name'] ?? 'Неизвестный файл',
              style: const TextStyle(fontSize: 16, color: Colors.grey),
            ),
            const SizedBox(height: 32),
            ElevatedButton.icon(
              onPressed: _isGenerating ? null : _generatePdf,
              icon: _isGenerating 
                  ? const SizedBox(
                      width: 20,
                      height: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.download),
              label: Text(_isGenerating ? 'Генерация...' : 'Скачать PDF'),
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.red,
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
