RELATÓRIO — ESTRUTURA ISAM (SIMULAÇÃO EM MEMÓRIA)

Este relatório descreve a modelagem, decisões de implementação, resultados experimentais e a análise do comportamento de uma estrutura ISAM (Indexed Sequential Access Method) simulada em Python.

Escopo: implementação didática em memória (sem persistência em disco), com índice estático (não há split/rebalance do índice). Quando uma folha primária enche, os registros adicionais são armazenados em uma cadeia de overflow.


1) MODELAGEM (ESTRUTURA DE DADOS)

1.1) Tipos e páginas

Registro (Record)
  - key: inteiro (critério de ordenação e busca)
  - value: payload (apenas informativo, não influencia a organização)

Página folha primária (LeafPage)
  - Armazena até leaf_capacity registros ordenados por key.
  - Mantém ponteiros next_leaf e prev_leaf (varredura sequencial para consultas por intervalo).
  - Mantém overflow_head apontando para a cadeia de páginas de overflow.

Página de overflow (OverflowPage)
  - Armazena até overflow_capacity registros ordenados por key.
  - Mantém next_overflow para encadear páginas.

1.2) Índice estático (fixo)

O índice é inicializado com separadores fixos (do enunciado):
  - Raiz: separador 40
  - 1º nível intermediário:
      ramo esquerdo: separadores 20, 33
      ramo direito: separadores 51, 63
  - 2º nível intermediário: cada nó aponta para uma folha.

Isso produz 6 folhas primárias (L0..L5). Por regra, um nó com n separadores possui n+1 filhos.

1.3) Carga inicial (condição do enunciado)

Cada folha começa com 2 registros ordenados:
  - L0: 10, 15
  - L1: 20, 27
  - L2: 33, 37
  - L3: 40, 46
  - L4: 51, 55
  - L5: 63, 97

Capacidades usadas no experimento:
  - leaf_capacity = 2
  - overflow_capacity = 2


2) DECISÕES DE IMPLEMENTAÇÃO

2.1) Inserção

  1. Localiza a folha via índice estático.
  2. Se a folha primária tiver espaço, insere ordenado.
  3. Se a folha primária estiver cheia, insere na cadeia de overflow:
     - cria a primeira página de overflow, se necessário;
     - caso contrário, percorre a cadeia até achar espaço;
     - se todas estiverem cheias, aloca uma nova página e encadeia.

2.2) Remoção

  - Remove na folha primária, se existir.
  - Caso contrário, percorre a cadeia de overflow.
  - Se uma página de overflow ficar vazia após a remoção, ela é desencadeada e liberada (entra numa lista de reutilização).

2.3) Busca por igualdade e por intervalo

  - Igualdade: busca na primária e, se não encontrar, percorre o overflow.
  - Intervalo: localiza a folha inicial e varre folhas sequenciais, visitando primária e overflow de cada folha.

2.4) Medição de custo (aproximada)

Foi adotado um custo baseado em páginas visitadas, típico de análise de estruturas indexadas:

  custo_total = index_pages + leaf_pages + overflow_pages

  - index_pages: nós/páginas do índice percorridos na descida.
  - leaf_pages: folhas primárias visitadas.
  - overflow_pages: páginas de overflow percorridas.


3) RESULTADOS EXPERIMENTAIS

Os resultados abaixo correspondem à execução do roteiro em demo.py (inserções → remoções → buscas) com as capacidades padrão.

3.1) Estado inicial

Todas as folhas começam sem overflow:
  - overflow_total = 0
  - tam_medio_cadeia = 0.00
  - tam_max_cadeia = 0

3.2) Inserções do roteiro

Inserções tentadas:
  18, 22, 27, 35, 41, 44, 63, 67, 83, 86, 121, 145

Observação importante: como 27 e 63 já existem na carga inicial, o roteiro tenta inserir chaves duplicadas. No experimento:
  - tentadas = 12
  - feitas = 10
  - duplicadas = 2 (27 e 63)

Métricas após inserções:
  - overflow_total = 7
  - tam_medio_cadeia = 1.17
  - tam_max_cadeia = 3

3.3) Remoções do roteiro

Remoções:
  27, 44, 67, 83, 145

  - removidas com sucesso = 5

Métricas após remoções:
  - overflow_total = 5
  - tam_medio_cadeia = 0.83
  - tam_max_cadeia = 1

3.4) Buscas (com custo)

Buscas por igualdade:
  22, 35, 44, 90

  - custo médio (igualdade) = 5.00 páginas

Buscas por intervalo:
  [20,50], [60,90], [120,150]

  - custo médio (intervalo) = 6.67 páginas


4) ANÁLISE DO COMPORTAMENTO

4.1) Formação de overflow

Como a capacidade da folha primária é 2 (e ela já começa cheia pela carga inicial), praticamente qualquer inserção cai diretamente em overflow, aumentando o número de páginas na cadeia.

Isso explica o crescimento rápido de overflow_total e o fato de algumas folhas (notavelmente L5) acumularem cadeias mais longas quando recebem várias chaves.

4.2) Efeito das remoções

Após remover chaves que estavam em overflow, páginas podem ficar vazias e são desencadeadas, reduzindo:
  - o total de páginas de overflow
  - o tamanho máximo das cadeias

No experimento, o tam_max_cadeia caiu de 3 para 1, indicando que cadeias longas foram encurtadas.

4.3) Custo das buscas

Igualdade: o custo é dominado por (i) descida no índice e (ii) páginas de overflow percorridas na folha alvo.
Intervalo: além do custo de localizar a folha inicial, há crescimento proporcional ao número de folhas visitadas e aos overflows dessas folhas.


5) COMO REPRODUZIR

Execute:
  python demo.py

O script imprime:
  - a árvore inicial
  - a árvore e métricas após inserções
  - a árvore e métricas após remoções
  - custos das buscas e a árvore após as buscas
