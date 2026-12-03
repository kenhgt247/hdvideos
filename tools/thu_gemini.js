// Kiểm tra khoá Gemini: gửi 1 câu rất ngắn, in mã lỗi + lời báo của Google (không in khoá).
(async () => {
  const key = process.env.GEMINI_KEY || '';
  console.log('CO_KHOA', key ? 'co (' + key.length + ' ky tu)' : 'KHONG');
  const lm = await fetch('https://generativelanguage.googleapis.com/v1beta/models?pageSize=5', { headers: { 'x-goog-api-key': key } });
  console.log('DS_MODEL', lm.status, (await lm.text()).slice(0, 200).replace(/\s+/g, ' '));
  for (const model of ['gemini-flash-latest', 'gemini-3.5-flash-lite', 'gemini-embedding-001']) {
    const emb = model.includes('embedding');
    const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:${emb ? 'embedContent' : 'generateContent'}`, {
      method: 'POST', headers: { 'content-type': 'application/json', 'x-goog-api-key': key },
      body: JSON.stringify(emb ? { content: { parts: [{ text: 'chào' }] } } : { contents: [{ role: 'user', parts: [{ text: 'Trả lời đúng 1 chữ: chào' }] }], generationConfig: { maxOutputTokens: 20 } }),
    });
    const t = await r.text();
    console.log('KET_QUA', model, r.status, t.slice(0, 600).replace(/\s+/g, ' '));
  }
})();
