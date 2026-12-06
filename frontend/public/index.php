<?php
declare(strict_types=1);

/*
 * Configuração pública do cliente. Nenhum segredo é lido ou exposto aqui.
 *
 * API_MODE=proxy  (padrão) o navegador chama /api.php, que repassa as requisições à API.
 * API_MODE=direct o navegador chama a API diretamente em API_PUBLIC_URL (exige CORS na API).
 * MAX_UPLOAD_MB   limite exibido e validado no navegador (a API valida novamente).
 */
$apiMode = getenv('API_MODE') === 'direct' ? 'direct' : 'proxy';
$apiPublicUrl = rtrim((string) (getenv('API_PUBLIC_URL') ?: 'http://127.0.0.1:8000'), '/');
$maxUploadMb = max(1, min(100, (int) (getenv('MAX_UPLOAD_MB') ?: 10)));

$clientConfig = [
    'apiMode' => $apiMode,
    'apiBase' => $apiMode === 'direct' ? $apiPublicUrl : '/api.php',
    'maxUploadMb' => $maxUploadMb,
];

$connectSrc = "'self'" . ($apiMode === 'direct' ? ' ' . $apiPublicUrl : '');
header(
    "Content-Security-Policy: default-src 'self'; script-src 'self'; "
    . "style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
    . "img-src 'self' blob: data:; connect-src {$connectSrc}; object-src 'none'; "
    . "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
);
header('Referrer-Policy: no-referrer');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');
header('Permissions-Policy: camera=(), microphone=(), geolocation=()');
if (($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https') {
    header('Strict-Transport-Security: max-age=31536000; includeSubDomains');
}
?>
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="description" content="ConverteAqui: converta, comprima e redimensione imagens de forma simples e prática.">
    <meta name="theme-color" content="#102A43">
    <title>ConverteAqui — Imagens no tamanho certo</title>
    <link rel="icon" type="image/png" href="/assets/images/favicon.png">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap">
    <link rel="stylesheet" href="/assets/css/style.css">
    <link rel="stylesheet" href="/assets/css/footer.css">
    <script id="app-config" type="application/json"><?= json_encode($clientConfig, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_UNESCAPED_SLASHES) ?></script>
    <script type="module" src="/assets/js/app.js"></script>
</head>
<body id="top">
    <a class="skip-link" href="#main">Pular para o conteúdo</a>

    <!-- Ícones lineares locais (traço no estilo Lucide). -->
    <svg class="icon-sprite" aria-hidden="true" focusable="false">
        <symbol id="i-upload" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/></symbol>
        <symbol id="i-image" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/></symbol>
        <symbol id="i-download" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/></symbol>
        <symbol id="i-trash" viewBox="0 0 24 24"><path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></symbol>
        <symbol id="i-refresh" viewBox="0 0 24 24"><path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/><path d="M8 16H3v5"/></symbol>
        <symbol id="i-logout" viewBox="0 0 24 24"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/></symbol>
        <symbol id="i-sliders" viewBox="0 0 24 24"><path d="M4 21v-7"/><path d="M4 10V3"/><path d="M12 21v-9"/><path d="M12 8V3"/><path d="M20 21v-5"/><path d="M20 12V3"/><path d="M2 14h4"/><path d="M10 8h4"/><path d="M18 16h4"/></symbol>
        <symbol id="i-x" viewBox="0 0 24 24"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></symbol>
        <symbol id="i-check" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></symbol>
        <symbol id="i-alert" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M12 8v4"/><path d="M12 16h.01"/></symbol>
        <symbol id="i-info" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></symbol>
        <symbol id="i-history" viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/></symbol>
        <symbol id="i-wand" viewBox="0 0 24 24"><path d="m21.64 3.64-1.28-1.28a1.21 1.21 0 0 0-1.72 0L2.36 18.64a1.21 1.21 0 0 0 0 1.72l1.28 1.28a1.2 1.2 0 0 0 1.72 0L21.64 5.36a1.2 1.2 0 0 0 0-1.72"/><path d="m14 7 3 3"/><path d="M5 6v4"/><path d="M19 14v4"/><path d="M10 2v2"/><path d="M7 8H3"/><path d="M21 16h-4"/><path d="M11 3H9"/></symbol>
        <symbol id="i-file" viewBox="0 0 24 24"><path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/></symbol>
    </svg>

    <header class="site-header">
        <div class="container header-inner">
            <a class="brand" href="#converter" aria-label="ConverteAqui, página inicial">
                <img class="brand-full" src="/assets/images/logo-horizontal.png" alt="" width="640" height="188">
                <img class="brand-symbol" src="/assets/images/logo-symbol.png" alt="" width="40" height="40">
            </a>

            <nav class="main-nav" aria-label="Principal" data-auth-only="in" hidden>
                <a href="#converter" data-nav="converter">
                    <svg class="icon" aria-hidden="true"><use href="#i-wand"/></svg><span>Converter</span>
                </a>
                <a href="#historico" data-nav="historico">
                    <svg class="icon" aria-hidden="true"><use href="#i-history"/></svg><span>Histórico</span>
                </a>
            </nav>

            <div class="account">
                <div class="account-in" data-auth-only="in" hidden>
                    <span class="account-id">
                        <span class="account-name" id="account-name"></span>
                        <span class="account-email" id="account-email"></span>
                    </span>
                    <button type="button" class="btn btn-ghost btn-sm" id="logout-button">
                        <svg class="icon" aria-hidden="true"><use href="#i-logout"/></svg><span>Sair</span>
                    </button>
                </div>
                <div class="account-out" data-auth-only="out">
                    <button type="button" class="btn btn-ghost btn-sm" data-open-auth="login">Entrar</button>
                    <button type="button" class="btn btn-primary btn-sm" data-open-auth="register">Criar conta</button>
                </div>
            </div>
        </div>
    </header>

    <main id="main" class="container main" tabindex="-1">
        <p class="boot-state" id="boot-state" role="status">Carregando…</p>

        <section class="view view-auth" id="view-auth" aria-labelledby="auth-headline" hidden>
            <div class="auth-intro">
                <p class="eyebrow">Imagens no tamanho certo.</p>
                <h1 id="auth-headline">Suas imagens no tamanho certo.</h1>
                <p class="lead">Comprima, converta e ajuste as dimensões em poucos passos.</p>
                <ol class="steps">
                    <li><span class="step-num" aria-hidden="true">1</span><span><strong>Envie</strong> uma imagem JPG, PNG ou WebP de até <span data-max-upload></span>.</span></li>
                    <li><span class="step-num" aria-hidden="true">2</span><span><strong>Escolha</strong> formato, proporção ou dimensões e nível de compressão.</span></li>
                    <li><span class="step-num" aria-hidden="true">3</span><span><strong>Compare</strong> com o original, salve e baixe quando quiser.</span></li>
                </ol>
                <p class="muted small">Seus arquivos ficam vinculados à sua conta e não são visíveis para outros usuários.</p>
            </div>

            <div class="card auth-card">
                <div class="tabs" role="tablist" aria-label="Acesso">
                    <button type="button" role="tab" class="tab" id="tab-login" aria-controls="panel-login" aria-selected="true" data-auth-tab="login">Entrar</button>
                    <button type="button" role="tab" class="tab" id="tab-register" aria-controls="panel-register" aria-selected="false" tabindex="-1" data-auth-tab="register">Criar conta</button>
                </div>

                <div class="alert" id="auth-alert" role="alert" hidden></div>

                <div role="tabpanel" id="panel-login" aria-labelledby="tab-login">
                    <form id="login-form" class="form" novalidate>
                        <div class="field">
                            <label for="login-email">E-mail</label>
                            <input id="login-email" name="email" type="email" autocomplete="email" required maxlength="254" aria-describedby="login-email-error">
                            <p class="field-error" id="login-email-error" hidden></p>
                        </div>
                        <div class="field">
                            <label for="login-password">Senha</label>
                            <input id="login-password" name="password" type="password" autocomplete="current-password" required maxlength="128" aria-describedby="login-password-error">
                            <p class="field-error" id="login-password-error" hidden></p>
                        </div>
                        <button type="submit" class="btn btn-primary btn-block">Entrar</button>
                    </form>
                </div>

                <div role="tabpanel" id="panel-register" aria-labelledby="tab-register" hidden>
                    <form id="register-form" class="form" novalidate>
                        <div class="field">
                            <label for="register-name">Nome</label>
                            <input id="register-name" name="name" type="text" autocomplete="name" required maxlength="100" aria-describedby="register-name-error">
                            <p class="field-error" id="register-name-error" hidden></p>
                        </div>
                        <div class="field">
                            <label for="register-email">E-mail</label>
                            <input id="register-email" name="email" type="email" autocomplete="email" required maxlength="254" aria-describedby="register-email-error">
                            <p class="field-error" id="register-email-error" hidden></p>
                        </div>
                        <div class="field">
                            <label for="register-password">Senha</label>
                            <input id="register-password" name="password" type="password" autocomplete="new-password" required minlength="8" maxlength="128" aria-describedby="register-password-hint register-password-error">
                            <p class="field-hint" id="register-password-hint">De 8 a 128 caracteres.</p>
                            <p class="field-error" id="register-password-error" hidden></p>
                        </div>
                        <button type="submit" class="btn btn-primary btn-block">Criar conta</button>
                    </form>
                </div>
            </div>
        </section>

        <section class="view" id="view-converter" aria-labelledby="converter-headline" hidden>
            <div class="page-head">
                <div>
                    <h1 id="converter-headline">Suas imagens no tamanho certo.</h1>
                    <p class="lead">Comprima, converta e ajuste as dimensões em poucos passos.</p>
                </div>
            </div>

            <div class="stage" id="stage-select">
                <div class="dropzone" id="dropzone">
                    <input class="visually-hidden" type="file" id="file-input" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" aria-describedby="dropzone-rules">
                    <label for="file-input" class="dropzone-label">
                        <span class="dropzone-icon" aria-hidden="true"><svg class="icon icon-lg"><use href="#i-upload"/></svg></span>
                        <span class="dropzone-title">Arraste uma imagem para cá</span>
                        <span class="dropzone-sub">ou <span class="link-like">clique para escolher um arquivo</span></span>
                        <span class="dropzone-rules" id="dropzone-rules">JPG/JPEG, PNG ou WebP · até <span data-max-upload></span> · máximo de 16 megapixels · sem animação</span>
                    </label>
                </div>
                <p class="field-error dropzone-error" id="dropzone-error" role="alert" hidden></p>

                <div class="card file-card" id="file-card" hidden>
                    <div class="file-thumb checker">
                        <img id="file-thumb" alt="Pré-visualização local da imagem selecionada">
                    </div>
                    <div class="file-info">
                        <p class="file-name" id="file-name"></p>
                        <dl class="meta-list" id="file-meta"></dl>
                        <p class="muted small">A imagem ainda não foi enviada. Confira e confirme o envio.</p>
                        <div class="actions">
                            <button type="button" class="btn btn-primary" id="upload-button">
                                <svg class="icon" aria-hidden="true"><use href="#i-upload"/></svg><span>Enviar imagem</span>
                            </button>
                            <button type="button" class="btn btn-secondary" id="file-clear-button">
                                <svg class="icon" aria-hidden="true"><use href="#i-x"/></svg><span>Escolher outra</span>
                            </button>
                        </div>
                    </div>
                </div>
            </div>

            <div class="stage" id="stage-edit" hidden>
                <div class="edit-bar">
                    <div class="edit-bar-file">
                        <svg class="icon" aria-hidden="true"><use href="#i-file"/></svg>
                        <span><strong id="edit-file-name"></strong> <span class="muted" id="edit-file-meta"></span></span>
                    </div>
                    <div class="actions">
                        <button type="button" class="btn btn-ghost btn-sm" id="download-original-button">
                            <svg class="icon" aria-hidden="true"><use href="#i-download"/></svg><span>Baixar original</span>
                        </button>
                        <button type="button" class="btn btn-secondary btn-sm" id="new-image-button">
                            <svg class="icon" aria-hidden="true"><use href="#i-upload"/></svg><span>Nova imagem</span>
                        </button>
                    </div>
                </div>

                <div class="workspace">
                    <div class="compare" aria-label="Comparação entre original e resultado" role="region">
                        <figure class="pane">
                            <div class="pane-head">
                                <span class="pane-title">Original</span>
                                <span class="badge badge-neutral">Salvo na conta</span>
                            </div>
                            <div class="pane-media checker">
                                <img id="original-image" alt="Imagem original">
                            </div>
                            <figcaption><dl class="meta-list" id="original-meta"></dl></figcaption>
                        </figure>

                        <figure class="pane" id="output-pane" data-mode="preview">
                            <div class="pane-head">
                                <span class="pane-title" id="output-title">Prévia</span>
                                <span class="badge badge-warning" id="output-badge">Temporária · não salva</span>
                                <div class="pane-switch" id="output-switch" role="group" aria-label="Exibir no painel da direita" hidden>
                                    <button type="button" class="chip" data-output-mode="preview" aria-pressed="true">Prévia</button>
                                    <button type="button" class="chip" data-output-mode="result" aria-pressed="false">Resultado salvo</button>
                                </div>
                            </div>
                            <div class="pane-media checker">
                                <img id="output-image" alt="">
                                <p class="pane-placeholder" id="output-placeholder">Gerando prévia…</p>
                            </div>
                            <figcaption>
                                <dl class="meta-list" id="output-meta"></dl>
                                <p class="pane-note" id="output-note"></p>
                            </figcaption>
                        </figure>
                    </div>

                    <form class="card editor" id="editor-form" novalidate aria-labelledby="editor-title">
                        <h2 class="editor-title" id="editor-title">
                            <svg class="icon" aria-hidden="true"><use href="#i-sliders"/></svg>Ajustes
                        </h2>

                        <fieldset class="group">
                            <legend>Formato de saída</legend>
                            <div class="segmented">
                                <label><input type="radio" name="output_format" value="jpeg"><span>JPEG</span></label>
                                <label><input type="radio" name="output_format" value="png"><span>PNG</span></label>
                                <label><input type="radio" name="output_format" value="webp" checked><span>WebP</span></label>
                            </div>
                        </fieldset>

                        <fieldset class="group" id="quality-group">
                            <legend>Compressão</legend>
                            <div class="field" id="quality-mode-panel">
                                <span class="sublabel">Controle de qualidade</span>
                                <div class="segmented segmented-2" style="grid-template-columns: repeat(2, minmax(0, 1fr));">
                                    <label><input type="radio" name="quality_mode" value="manual" checked><span>Manual</span></label>
                                    <label><input type="radio" name="quality_mode" value="psnr"><span>Por PSNR</span></label>
                                </div>
                            </div>
                            <div class="presets" role="group" aria-label="Níveis de compressão">
                                <button type="button" class="chip" data-quality-preset="90">Alta qualidade</button>
                                <button type="button" class="chip" data-quality-preset="80">Equilibrada</button>
                                <button type="button" class="chip" data-quality-preset="60">Leve</button>
                                <button type="button" class="chip" data-quality-preset="40">Máxima redução</button>
                            </div>
                            <div class="field" id="psnr-field" hidden>
                                <div class="range-head">
                                    <label for="psnr-target">PSNR mínimo desejado</label>
                                    <output for="psnr-target" id="psnr-output">35,0 dB</output>
                                </div>
                                <input type="range" id="psnr-target" name="psnr_target_db" min="20" max="50" step="0.5" value="35" aria-describedby="psnr-hint">
                                <p class="field-hint" id="psnr-hint">A API ajustará a qualidade automaticamente para atingir esta meta. Metas mais altas tendem a gerar arquivos maiores.</p>
                            </div>
                            <div class="field">
                                <div class="range-head">
                                    <label for="quality">Qualidade</label>
                                    <output for="quality" id="quality-output">80</output>
                                </div>
                                <input type="range" id="quality" name="quality" min="1" max="95" step="1" value="80" aria-describedby="quality-hint">
                                <p class="field-hint" id="quality-hint">Valores menores geram arquivos menores, com mais perda visual.</p>
                            </div>
                            <label class="check" id="lossless-field">
                                <input type="checkbox" name="lossless" id="lossless">
                                <span>WebP sem perdas (ignora a qualidade)</span>
                            </label>
                        </fieldset>

                        <fieldset class="group">
                            <legend>Dimensões</legend>
                            <div class="segmented segmented-3">
                                <label><input type="radio" name="resize_mode" value="keep" checked><span>Manter</span></label>
                                <label><input type="radio" name="resize_mode" value="ratio"><span>Proporção</span></label>
                                <label><input type="radio" name="resize_mode" value="custom"><span>Personalizado</span></label>
                            </div>

                            <div class="subpanel" id="ratio-panel" hidden>
                                <p class="sublabel" id="ratio-label">Proporção</p>
                                <div class="ratio-grid" role="radiogroup" aria-labelledby="ratio-label">
                                    <label><input type="radio" name="aspect_ratio" value="1:1" checked><span>1:1</span></label>
                                    <label><input type="radio" name="aspect_ratio" value="4:3"><span>4:3</span></label>
                                    <label><input type="radio" name="aspect_ratio" value="3:2"><span>3:2</span></label>
                                    <label><input type="radio" name="aspect_ratio" value="16:9"><span>16:9</span></label>
                                    <label><input type="radio" name="aspect_ratio" value="3:4"><span>3:4</span></label>
                                    <label><input type="radio" name="aspect_ratio" value="2:3"><span>2:3</span></label>
                                    <label><input type="radio" name="aspect_ratio" value="9:16"><span>9:16</span></label>
                                </div>
                                <div class="field-row">
                                    <div class="field">
                                        <label for="reference_dimension">Lado de referência</label>
                                        <select id="reference_dimension" name="reference_dimension">
                                            <option value="width">Largura</option>
                                            <option value="height">Altura</option>
                                        </select>
                                    </div>
                                    <div class="field">
                                        <label for="reference_size">Tamanho (px)</label>
                                        <input type="number" id="reference_size" name="reference_size" min="1" max="8000" step="1" inputmode="numeric" aria-describedby="reference-size-hint reference-size-error">
                                    </div>
                                </div>
                                <p class="field-hint" id="reference-size-hint">Opcional. Vazio usa o tamanho original do lado escolhido.</p>
                                <p class="field-error" id="reference-size-error" hidden></p>
                                <p class="note"><svg class="icon" aria-hidden="true"><use href="#i-info"/></svg>O enquadramento usa recorte central: partes das bordas podem ser cortadas.</p>
                            </div>

                            <div class="subpanel" id="custom-panel" hidden>
                                <div class="field-row">
                                    <div class="field">
                                        <label for="width">Largura (px)</label>
                                        <input type="number" id="width" name="width" min="1" max="8000" step="1" inputmode="numeric" aria-describedby="custom-hint custom-error">
                                    </div>
                                    <div class="field">
                                        <label for="height">Altura (px)</label>
                                        <input type="number" id="height" name="height" min="1" max="8000" step="1" inputmode="numeric" aria-describedby="custom-hint custom-error">
                                    </div>
                                </div>
                                <p class="field-hint" id="custom-hint">Informe um ou os dois lados. Com apenas um, a proporção original é mantida.</p>
                                <p class="field-error" id="custom-error" hidden></p>
                                <div class="fit-options" id="fit-options">
                                    <p class="sublabel" id="fit-label">Encaixe na caixa</p>
                                    <div role="radiogroup" aria-labelledby="fit-label" class="stack">
                                        <label class="radio-card">
                                            <input type="radio" name="fit" value="contain" checked>
                                            <span><strong>Conter</strong> Mostra a imagem inteira dentro das medidas, sem cortar nem deformar. Um dos lados pode ficar menor.</span>
                                        </label>
                                        <label class="radio-card">
                                            <input type="radio" name="fit" value="cover">
                                            <span><strong>Preencher</strong> Ocupa exatamente as medidas e <em>pode recortar</em> as bordas.</span>
                                        </label>
                                    </div>
                                    <p class="field-hint" id="fit-hint" hidden>Informe largura e altura para escolher o encaixe.</p>
                                </div>
                            </div>

                            <label class="check" id="upscale-field" hidden>
                                <input type="checkbox" name="allow_upscale" id="allow_upscale">
                                <span>Permitir ampliar além do tamanho original</span>
                            </label>
                        </fieldset>

                        <div class="summary">
                            <p class="sublabel">Parâmetros escolhidos</p>
                            <dl class="meta-list" id="params-summary"></dl>
                            <details class="payload">
                                <summary>Ver dados enviados à API</summary>
                                <pre id="params-json"></pre>
                            </details>
                        </div>

                        <div class="alert alert-danger" id="editor-alert" role="alert" hidden></div>

                        <button type="submit" class="btn btn-primary btn-block" id="convert-button">
                            <svg class="icon" aria-hidden="true"><use href="#i-wand"/></svg><span>Converter imagem</span>
                        </button>
                    </form>
                </div>

                <section class="card result-card" id="result-card" aria-labelledby="result-title" hidden tabindex="-1">
                    <div class="result-head">
                        <h2 id="result-title"><svg class="icon icon-success" aria-hidden="true"><use href="#i-check"/></svg>Resultado salvo no histórico</h2>
                        <p class="muted small" id="result-date"></p>
                    </div>
                    <dl class="result-stats" id="result-stats"></dl>
                    <p class="muted small">O percentual compara apenas o tamanho em bytes e não mede a qualidade visual.</p>
                    <div class="actions">
                        <button type="button" class="btn btn-primary" id="result-download-button">
                            <svg class="icon" aria-hidden="true"><use href="#i-download"/></svg><span>Baixar imagem</span>
                        </button>
                        <button type="button" class="btn btn-secondary" id="result-new-button">
                            <svg class="icon" aria-hidden="true"><use href="#i-upload"/></svg><span>Nova conversão</span>
                        </button>
                        <a class="btn btn-ghost" href="#historico">
                            <svg class="icon" aria-hidden="true"><use href="#i-history"/></svg><span>Ver no histórico</span>
                        </a>
                    </div>
                </section>
            </div>
        </section>

        <section class="view" id="view-history" aria-labelledby="history-headline" hidden>
            <div class="page-head">
                <div>
                    <h1 id="history-headline">Histórico</h1>
                    <p class="lead">Originais enviados e as versões geradas a partir deles.</p>
                </div>
                <button type="button" class="btn btn-secondary btn-sm" id="history-refresh">
                    <svg class="icon" aria-hidden="true"><use href="#i-refresh"/></svg><span>Atualizar</span>
                </button>
            </div>
            <div id="history-content" aria-live="polite" aria-busy="false"></div>
        </section>
    </main>

    <footer class="site-footer">
        <div class="container footer-inner">
            <a class="footer-brand" href="#top">ConverteAqui</a>
            <nav class="footer-nav" aria-label="Links do rodapé">
                <a href="#converter">Conversor</a>
                <a href="#historico">Histórico</a>
            </nav>
            <a class="footer-top-link" href="#top">Voltar ao topo <span aria-hidden="true">↑</span></a>
        </div>
    </footer>

    <div class="toast-region" id="toast-region" role="status" aria-live="polite"></div>

    <dialog class="dialog" id="confirm-dialog" aria-labelledby="confirm-title" aria-describedby="confirm-message">
        <form method="dialog">
            <h2 id="confirm-title"></h2>
            <p id="confirm-message"></p>
            <div class="actions actions-end">
                <button type="submit" class="btn btn-secondary" value="cancel">Cancelar</button>
                <button type="submit" class="btn btn-danger" value="confirm" id="confirm-ok">Excluir</button>
            </div>
        </form>
    </dialog>
</body>
</html>