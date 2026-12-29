# Roteiro de estudo: como explicar o projeto numa entrevista

Este projeto foi produzido com assistência de IA. Antes de apresentar como portfólio, execute o pipeline e revise o código; atribua apenas conhecimentos e contribuições que realmente consegue demonstrar.

1. **Problema:** empresas com material perecível precisam conciliar disponibilidade e desperdício por vencimento. A fila de demanda pode aumentar mesmo quando existe estoque total suficiente, porque vencimentos e prazos de entrega importam.
2. **Engenharia:** gere dados sintéticos, carregue a ingestão em CSV/SQLite, mostre os motivos de quarentena e a chave SKU × unidade × dia; explique por que relatar rejeições é melhor que apagar erros sem registro.
3. **Análise:** mostre a lógica FEFO, em que o lote com vencimento mais próximo sai primeiro. Mostre as identidades de conservação de estoque e demanda pendente.
4. **Experimento:** explique os 84 dias de calibração e o período cronológico posterior de 281 dias. Ambas as políticas veem a mesma demanda e as mesmas realizações possíveis de lead time. Compare os resultados reais do código, sem chamar valores simulados de economia da Embraer ou da Schaeffler.
5. **Conclusão:** o desafiante não venceu o baseline neste experimento. Um bom analista precisa saber impedir uma mudança injustificada, não apenas construir um dashboard bonito.
6. **BI:** mostre os arquivos de exportação, os filtros por centro/família e a fila de exposição. Demonstre a diferença entre somar unidades ao longo do tempo e somar uma fotografia de estoque (não se deve somar snapshots de dias diferentes como fluxo).
7. **Próximo passo:** como separar calibração, validação e teste de uma nova política? Como incluir lead time real, capacidade de fornecedor e custos aprovados pela operação?

## Perguntas técnicas para praticar

- Por que um índice único e a contagem de linhas são verificações complementares?
- Onde a informação futura poderia vazar na decisão de compra?
- Por que calcular fill rate como razão de somas em vez da média de porcentagens?
- Por que a comparação emparelhada usa cenários inteiros e não dias como observações independentes?
- Como identificar atraso futuro com um score de risco? O que significa average precision? O score é uma probabilidade?
- Como migrar o modelo SQL para uma arquitetura bronze/prata/ouro em Delta Lake sem alegar que esse ambiente foi realmente implantado?
