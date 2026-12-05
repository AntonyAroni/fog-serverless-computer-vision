// Plantilla de config.js. El config.js real NO va al repo (.gitignore):
// lo genera infra/publicar-panel a partir de las salidas del stack.
// Para probar en local sin publicar, ver panel/README.md.
window.FOGCV = {
  ambiente: "dev",
  apiUrl: "https://<id>.execute-api.us-east-1.amazonaws.com/dev",
  apiKey: "<key lectura>",
};
