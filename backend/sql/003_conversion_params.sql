-- Guarda o conjunto completo de parâmetros de processamento de cada conversão.
-- As colunas output_format, quality, target_width, target_height e resize_mode
-- continuam sendo o resumo validado pelo banco.
ALTER TABLE conversions
ADD COLUMN IF NOT EXISTS params JSONB;
