def compare_texts(text1, text2):
    # Упрощённое сравнение
    lines1 = text1.split('\n')
    lines2 = text2.split('\n')
    
    added = []
    removed = []
    changed = []
    
    # Находим различия
    for line in lines2:
        if line and line not in lines1:
            added.append({'text': line, 'type': 'added'})
    
    for line in lines1:
        if line and line not in lines2:
            removed.append({'text': line, 'type': 'removed'})
    
    # Считаем изменения
    total = len(added) + len(removed)
    
    return {
        'added': added,
        'removed': removed,
        'changed': changed,
        'stats': {
            'total_changes': total,
            'added_count': len(added),
            'removed_count': len(removed),
            'changed_count': len(changed)
        },
        'quality_analysis': {
            'improvements': [],
            'degradations': [],
            'quality_score': 50.0
        }
    }

def compare_documents(text1, text2):
    '''Compare two documents'''
    return compare_texts(text1, text2)
    



