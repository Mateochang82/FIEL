// Arranque de Swagger UI con archivos locales. Va en un archivo aparte (no en línea)
// porque la política de seguridad de contenido (CSP) solo permite scripts del propio sitio.
window.ui = SwaggerUIBundle({
  url: "/openapi.json",
  dom_id: "#swagger-ui",
  deepLinking: true,
  docExpansion: "list",
  tryItOutEnabled: true,
  persistAuthorization: true,
  validatorUrl: null,          // sin validador externo: nada sale a internet
  presets: [SwaggerUIBundle.presets.apis],
});
