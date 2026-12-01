import json, os, urllib.request, math
K = os.environ['K']
P = [("Ngày bé, ta sợ cha mẹ không về. Lớn lên, cha mẹ lại sợ ta chẳng về.", "Hồi nhỏ mình lo bố mẹ đi mãi không về, giờ bố mẹ lo mình đi mãi không về."),
     ("Ngày bé, ta sợ cha mẹ không về. Lớn lên, cha mẹ lại sợ ta chẳng về.", "Người ta khen cái cây cao, ít ai nhớ cái rễ nằm im dưới đất."),
     ("Đừng dành cả đời để lau sạch chiếc gương trong mắt người khác.", "Sống để người khác nhìn mình cho đẹp thì mệt cả đời."),
     ("Đừng dành cả đời để lau sạch chiếc gương trong mắt người khác.", "Tiền tiết kiệm được là đồng tiền mình kiếm hai lần."),
     ("Có người dành nửa đời kiếm tiền để có một mái nhà, rồi dành nửa đời còn lại mong có người về ăn cơm cùng.", "Nhà to mấy mà bữa cơm chỉ một bóng người thì cũng như nhà trọ."),
     ("Có người dành nửa đời kiếm tiền để có một mái nhà, rồi dành nửa đời còn lại mong có người về ăn cơm cùng.", "Lời hứa nhỏ mà giữ được thì nặng hơn lời thề to mà quên."),
     ("Bát cơm nguội mẹ để phần nói nhiều hơn mọi lời yêu thương.", "Mẹ không nói thương, mẹ chỉ để phần con cái đùi gà."),
     ("Im lặng đúng lúc là câu trả lời khôn nhất.", "Có những lúc không nói gì lại là cách nói hay nhất.")]
def emb(texts, model):
    body = {'requests': [{'model': 'models/' + model, 'content': {'parts': [{'text': t}]}, 'taskType': 'SEMANTIC_SIMILARITY', 'outputDimensionality': 256} for t in texts]}
    r = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents', json.dumps(body).encode(), {'content-type': 'application/json', 'x-goog-api-key': K})
    return [e['values'] for e in json.load(urllib.request.urlopen(r))['embeddings']]
def cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
for model in ['gemini-embedding-001']:
    try:
        flat = [t for p in P for t in p]; E = emb(flat, model)
        for i, p in enumerate(P): print(model, round(cos(E[2 * i], E[2 * i + 1]), 3), '|', p[0][:30], '~', p[1][:40])
    except Exception as e:
        print(model, 'LOI', getattr(e, 'read', lambda: str(e).encode())()[:300])
