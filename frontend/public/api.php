<?php
declare(strict_types=1);

/*
 * Proxy restrito entre o navegador e a API FastAPI.
 *
 * Existe porque a API não habilita CORS: com ele, o navegador fala apenas com a origem do
 * cliente PHP, e o PHP repassa a requisição à API (o README prevê o PHP consumindo a API por HTTP).
 *
 * Não é um proxy aberto: aceita apenas as rotas e métodos do contrato /api/v1, repassa somente
 * os cabeçalhos necessários e nunca altera a autenticação (o token Bearer vem do navegador).
 *
 * Variáveis de ambiente:
 *   API_INTERNAL_URL  endereço da API visto pelo servidor PHP (padrão http://127.0.0.1:8000)
 *   MAX_UPLOAD_MB     limite de upload (padrão 10; a API valida novamente)
 *
 * Para uploads de até 10 MB com o servidor embutido do PHP, aumente os limites do PHP:
 *   php -d upload_max_filesize=11M -d post_max_size=12M -S 127.0.0.1:8080 -t frontend/public
 */

// esta lista é a fronteira do proxy: somente os caminhos e métodos declarados podem alcançar a API.
const ROUTES = [
    '#^/api/v1/health$#' => ['GET'],
    '#^/api/v1/auth/(register|login)$#' => ['POST'],
    '#^/api/v1/auth/me$#' => ['GET'],
    '#^/api/v1/images$#' => ['GET', 'POST'],
    '#^/api/v1/images/\d{1,18}$#' => ['GET', 'PUT', 'DELETE'],
    '#^/api/v1/images/\d{1,18}/download$#' => ['GET'],
    '#^/api/v1/images/\d{1,18}/conversions$#' => ['POST'],
    '#^/api/v1/conversions$#' => ['GET'],
    '#^/api/v1/conversions/\d{1,18}$#' => ['GET', 'DELETE'],
    '#^/api/v1/conversions/\d{1,18}/download$#' => ['GET'],
];
const MAX_JSON_BYTES = 64 * 1024;
const FORWARDED_RESPONSE_HEADERS = ['content-type', 'content-disposition', 'content-length', 'www-authenticate'];

header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: no-referrer');
header('Cache-Control: no-store');

// mantém as falhas do proxy no formato JSON esperado pelo cliente.
function respond_error(int $status, string $detail): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['detail' => $detail], JSON_UNESCAPED_UNICODE);
    exit;
}

// converte os sufixos usados nas diretivas do PHP para bytes, permitindo comparar limites na mesma unidade.
function ini_bytes(string $value): int
{
    $value = trim($value);
    $number = (int) $value;
    return match (strtolower(substr($value, -1))) {
        'g' => $number * 1024 ** 3,
        'm' => $number * 1024 ** 2,
        'k' => $number * 1024,
        default => $number,
    };
}

if (!function_exists('curl_init')) {
    respond_error(503, 'Extensão cURL do PHP não habilitada no servidor do cliente.');
}

$method = strtoupper($_SERVER['REQUEST_METHOD'] ?? 'GET');
$route = $_GET['r'] ?? '';
if (!is_string($route) || $route === '' || strlen($route) > 200) {
    respond_error(404, 'Rota não encontrada.');
}

$allowed = null;
foreach (ROUTES as $pattern => $methods) {
    if (preg_match($pattern, $route) === 1) {
        $allowed = $methods;
        break;
    }
}
if ($allowed === null) {
    respond_error(404, 'Rota não encontrada.');
}
if (!in_array($method, $allowed, true)) {
    header('Allow: ' . implode(', ', $allowed));
    respond_error(405, 'Método não permitido.');
}

$apiBase = rtrim((string) (getenv('API_INTERNAL_URL') ?: 'http://127.0.0.1:8000'), '/');
$maxUploadBytes = max(1, min(100, (int) (getenv('MAX_UPLOAD_MB') ?: 10))) * 1024 * 1024;

$headers = ['Accept: ' . substr((string) ($_SERVER['HTTP_ACCEPT'] ?? 'application/json'), 0, 200)];
$authorization = $_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '';
if ($authorization === '' && function_exists('getallheaders')) {
    foreach (getallheaders() as $name => $value) {
        if (strcasecmp((string) $name, 'Authorization') === 0) {
            $authorization = (string) $value;
        }
    }
}
if ($authorization !== '') {
    if (preg_match('#^Bearer [A-Za-z0-9\-_.=]{1,4096}$#', $authorization) !== 1) {
        respond_error(401, 'Autenticação necessária ou token inválido.');
    }
    $headers[] = 'Authorization: ' . $authorization;
}

$curl = curl_init($apiBase . $route);
$options = [
    CURLOPT_CUSTOMREQUEST => $method,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_FOLLOWLOCATION => false,
    CURLOPT_CONNECTTIMEOUT => 5,
    CURLOPT_TIMEOUT => 120,
];

$contentType = strtolower((string) ($_SERVER['CONTENT_TYPE'] ?? ''));
$isUpload = $method === 'POST' && $route === '/api/v1/images';

if ($isUpload) {
    // O PHP já decodificou o multipart em $_FILES; o arquivo é reenviado com o mesmo campo "file".
    $contentLength = (int) ($_SERVER['CONTENT_LENGTH'] ?? 0);
    $postMax = ini_bytes((string) ini_get('post_max_size'));
    if (($postMax > 0 && $contentLength > $postMax) || $contentLength > $maxUploadBytes + 1024 * 1024) {
        respond_error(413, 'O arquivo excede o limite permitido.');
    }
    $file = $_FILES['file'] ?? null;
    if (!is_array($file) || is_array($file['error'] ?? null)) {
        respond_error(422, 'Envie um arquivo no campo "file".');
    }
    if (in_array($file['error'], [UPLOAD_ERR_INI_SIZE, UPLOAD_ERR_FORM_SIZE], true)) {
        respond_error(413, 'O arquivo excede o limite permitido.');
    }
    if ($file['error'] !== UPLOAD_ERR_OK || !is_uploaded_file($file['tmp_name'])) {
        respond_error(422, 'Não foi possível receber o arquivo enviado.');
    }
    $name = basename(str_replace('\\', '/', (string) $file['name'])) ?: 'imagem';
    $options[CURLOPT_POSTFIELDS] = [
        'file' => new CURLFile($file['tmp_name'], 'application/octet-stream', $name),
    ];
} elseif (in_array($method, ['POST', 'PUT'], true)) {
    if (!str_starts_with($contentType, 'application/json')) {
        respond_error(415, 'Envie os dados em JSON.');
    }
    $body = file_get_contents('php://input', false, null, 0, MAX_JSON_BYTES + 1);
    if ($body === false || strlen($body) > MAX_JSON_BYTES) {
        respond_error(413, 'Corpo da requisição muito grande.');
    }
    $headers[] = 'Content-Type: application/json';
    $options[CURLOPT_POSTFIELDS] = $body;
}

$responseHeaders = [];
$options[CURLOPT_HTTPHEADER] = $headers;
$options[CURLOPT_HEADERFUNCTION] = static function ($handle, string $line) use (&$responseHeaders): int {
    $parts = explode(':', $line, 2);
    if (count($parts) === 2) {
        $name = strtolower(trim($parts[0]));
        if (in_array($name, FORWARDED_RESPONSE_HEADERS, true)) {
            $responseHeaders[$name] = trim($parts[1]);
        }
    }
    return strlen($line);
};
curl_setopt_array($curl, $options);

$responseBody = curl_exec($curl);
if ($responseBody === false) {
    error_log('ConverteAqui proxy: falha ao contatar a API (' . curl_errno($curl) . ').');
    respond_error(502, 'A API não respondeu. Verifique se o servidor da API está em execução.');
}
$status = (int) curl_getinfo($curl, CURLINFO_RESPONSE_CODE);

http_response_code($status > 0 ? $status : 502);
foreach ($responseHeaders as $name => $value) {
    if ($name === 'content-length') {
        continue; // o php calcula o tamanho do corpo repassado
    }
    header(ucwords($name, '-') . ': ' . $value);
}
echo $responseBody;