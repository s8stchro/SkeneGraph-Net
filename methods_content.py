"""Methods reference panel shared by the per-play and corpus dashboards.

Returns a self-contained HTML fragment with the formulas for every metric
the app computes, rendered via KaTeX.

The fragment uses KaTeX delimiters:
    $...$       inline math
    $$...$$     display math
Auto-render runs the first time the Methods tab is shown.

The fragment is inserted into both dashboards via a literal placeholder
(`<!--METHODS_HTML-->`) and `str.replace`, so its curly braces don't have to
be escaped for `str.format`.
"""

from __future__ import annotations


def methods_panel_html() -> str:
    """Returns the HTML content of the Methods view tab."""
    return _HTML


_HTML = r"""<div class="methods-content">
  <p class="methods-intro">
    How every graph and every value in the dashboard is computed.  Each value
    is exact for the configuration selected &mdash; segmentation tab, network
    model, aggregation state &mdash; and changes with it.  Exported figures and
    tables record the configuration that produced them.
  </p>
  <p>Notation: $G = (V, E)$ is the undirected graph of the active
  configuration; $N$ the number of segments of the active segmentation; $S_i$
  the cast of segment $i$ under the active network model.</p>

  <article class="metric" style="background: #fbf8ec; border-left: 3px solid #d6c87a; padding: 8px 12px; margin-bottom: 18px;">
    <h4>Graph construction</h4>
    <p>Nodes are characters.  An edge joins two characters who belong to the
    same segment's cast.  Edges are undirected and record co-occurrence only:
    addressee annotation (<code>@toWhom</code>) is parsed but not used.</p>
    <ol>
      <li>The play is cut into segments by the active segmentation.</li>
      <li>Each segment's cast $S_i$ is taken under the active network
      model.</li>
      <li>Each cast is joined into a clique; $G$ is the union of the cliques.
      Excepted is the pair of a collective and a character declared
      <code>partOf</code> it (a chorus and its half-choruses): they can share
      the cast of a large or middle sequence that contains a split or a merge,
      and are not joined.</li>
    </ol>
    <p><b>Segmentation</b> (tabs):</p>
    <ul>
      <li><b>stage directions</b> (<code>sd</code>) &mdash; a segment opens at
      each $\langle\mathrm{stage}\rangle$ holding at least one move that
      changes who is on stage: <code>entrance</code>, <code>exit</code>,
      <code>onStage</code>, <code>merge</code>, <code>split</code>
      (&sect;9).  One segment per such
      $\langle\mathrm{stage}\rangle$, whatever the number of moves inside
      it, which all take effect at that one boundary: grouping moves in
      one $\langle\mathrm{stage}\rangle$ is how the encoder says they are
      a single beat, and the same events set in adjacent ones would open a
      segment each.  In <i>Lysistrata</i> 70 such moves sit in 64
      $\langle\mathrm{stage}\rangle$s, five of them holding more than one.
      The empty <code>&lt;move type="onStage"/&gt;</code> that closes a
      play stays in the segment the final exit opened, both describing an
      empty stage, so the spine has 63.</li>
      <li><b>large sequences</b> &mdash; one segment per
      <code>&lt;milestone unit="large-seq"/&gt;</code> (act level).</li>
      <li><b>middle sequences</b> &mdash; one segment per
      <code>&lt;milestone unit="middle-seq"/&gt;</code> (scene level).</li>
    </ul>
    <p>A segment's <b>stage cast</b> (<code>characters_present</code>):
    under <code>sd</code>, the characters on stage after the segment's opening
    moves; under the two sequence segmentations, every character on stage at
    any moment of the unit &mdash; at its start or after any move inside it.
    In both cases anyone given an $\langle\mathrm{sp}\rangle$ in the segment
    is added.  Milestones carrying <code>@source</code> or <code>@resp</code>
    (parallel segmentations) are ignored; text before a sequence's first
    milestone belongs to no unit of it (the parser logs it).</p>
    <p><b>Network model</b> (radio):</p>
    <table style="font-size: 12.5px; border-collapse: collapse; margin: 8px 0;">
      <tr><th style="text-align: left; padding-right: 16px;">model</th>
          <th style="text-align: left; padding-right: 16px;">node set $V$</th>
          <th style="text-align: left;">segment cast $S_i$</th></tr>
      <tr><td><b>stage co-presence</b> (default)</td>
          <td>every character in some segment's stage cast</td>
          <td>the stage cast of segment $i$</td></tr>
      <tr><td><b>speaking cast on play level</b></td>
          <td>characters given $\geq 1$ $\langle\mathrm{sp}\rangle$ in the
          play; a speaking collective's silent parts are first rewritten to
          it (&sect;7)</td>
          <td>the stage cast of segment $i$, $\cap\, V$</td></tr>
      <tr><td><b>speaking cast on segment level</b></td>
          <td>characters given $\geq 1$ $\langle\mathrm{sp}\rangle$ in the
          play (no &sect;7 rewrite)</td>
          <td>the characters given an $\langle\mathrm{sp}\rangle$ in
          segment $i$</td></tr>
    </table>
    <p>A character is given an $\langle\mathrm{sp}\rangle$ when its
    <code>@who</code> names them, whether or not its text survives (&sect;4).
    On the stage-direction segmentation the two speaking models merge
    segments whose boundary they cannot see (&sect;9), so $N$ differs between
    models; the sequence segmentations are the same under all three.</p>
    <p><b>Edge weight</b> $w(u, v)$: the number of segments whose cast holds
    both (default, <code>--weight segments</code>), or with
    <code>--weight words</code> the words spoken in those segments by anyone
    (&sect;4).  Weighted degree and eigenvector centrality use $w$; all other
    measures ignore it.</p>
  </article>

  <section class="methods-section">
    <h3>1. Network-level metrics</h3>

    <article class="metric">
      <h4>order</h4>
      <p>$|V|$.</p>
      <p class="note"><code>metrics.json</code> keeps DraCor's field names:
      <code>size</code> holds $|V|$, <code>numEdges</code> holds $|E|$.</p>
    </article>

    <article class="metric">
      <h4>edges</h4>
      <p>$|E|$: the pairs $\{u, v\}$ joined in at least one segment.  A pair
      counts once; recurrence is carried by $w$.</p>
    </article>

    <article class="metric">
      <h4>density</h4>
      <p>$$d = \frac{2 \, |E|}{|V| \, (|V| - 1)}$$</p>
      <p>$0$ for $|V| < 2$.  Since $d = \langle k \rangle / (|V| - 1)$, at a
      constant average degree density falls as $|V|$ grows; it changes with
      the node set as well as with the connections.</p>
    </article>

    <article class="metric">
      <h4>average degree</h4>
      <p>$$\langle k \rangle = \frac{2 \, |E|}{|V|}$$</p>
    </article>

    <article class="metric">
      <h4>max degree, max-degree ids</h4>
      <p>$$k_{\max} = \max_{v \in V} \deg(v)$$</p>
      <p>All characters attaining it are listed.</p>
    </article>

    <article class="metric">
      <h4>diameter, average path length</h4>
      <p>$$D = \max_{\{u, v\} \in P} d(u, v), \qquad
         \langle d \rangle = \frac{1}{|P|} \sum_{\{u, v\} \in P} d(u, v)$$</p>
      <p>$d(u, v)$ is the unweighted shortest-path distance; $P$ is the set
      of pairs joined by a path, so pairs in different components do not
      enter (DraCor's convention).  Both are $0$ for a graph without edges.
      Where $D \le 2$, $\langle d \rangle = 2 - |E| / |P|$.</p>
    </article>

    <article class="metric">
      <h4>average clustering coefficient</h4>
      <p>$$\langle C \rangle = \frac{1}{|V|} \sum_{v \in V} C(v)$$</p>
      <p>Mean of the local coefficients of &sect;2, over all of $V$:
      characters with fewer than two neighbours enter with $0$.  Unweighted
      (<code>nx.average_clustering</code>).</p>
      <p class="note">Every segment's cast is a clique, so all triples within
      one segment are closed by construction.  A closed triple means each pair
      shared some segment, not necessarily the same one.</p>
    </article>

    <article class="metric">
      <h4>number of connected components</h4>
      <p>$c(G)$, the number of maximal connected subgraphs; an isolated
      character is a component of its own.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>2. Per-character (centrality) metrics</h3>

    <article class="metric">
      <h4>degree, weighted degree</h4>
      <p>$$\deg(v) = |N(v)|, \qquad
         \deg_w(v) = \sum_{u \in N(v)} w(u, v)$$</p>
      <p>$N(v)$: the characters joined to $v$.  With the default weight, each
      segment containing $v$ adds the number of characters $v$ is joined to
      there.</p>
    </article>

    <article class="metric">
      <h4>betweenness centrality</h4>
      <p>$$B(v) = \frac{2}{(|V| - 1)(|V| - 2)}
         \sum_{\substack{\{s, t\} \subseteq V \setminus \{v\} \\ s \neq t}}
         \frac{\sigma_{st}(v)}{\sigma_{st}}$$</p>
      <p>$\sigma_{st}$: the number of shortest $s$&ndash;$t$ paths;
      $\sigma_{st}(v)$: those passing through $v$.  Unweighted, normalised to
      $[0, 1]$ (<code>nx.betweenness_centrality</code>,
      <code>normalized=True</code>).  A pair in different components
      contributes $0$ and is still counted in the prefactor.  $0$ for
      $|V| < 3$.</p>
    </article>

    <article class="metric">
      <h4>closeness centrality</h4>
      <p>$$C(v) = \frac{|V_v| - 1}{|V| - 1} \cdot
         \frac{|V_v| - 1}{\sum_{u \in V_v \setminus \{v\}} d(v, u)}$$</p>
      <p>$V_v$: the component containing $v$.  Unweighted, with the
      Wasserman&ndash;Faust factor (first fraction), which is $1$ when $G$ is
      connected (<code>nx.closeness_centrality</code>).  $0$ for an isolated
      character.</p>
    </article>

    <article class="metric">
      <h4>eigenvector centrality</h4>
      <p>$$\lambda x_v = \sum_{u \in N(v)} w(u,v) \, x_u$$</p>
      <p>$\mathbf{x}$: the principal eigenvector of the weighted adjacency
      matrix (<code>nx.eigenvector_centrality_numpy</code>).  Computed for each
      connected component separately and normalised to unit Euclidean length
      within it, so values compare within a component, not across components;
      $0$ for an isolated character.</p>
      <p class="note">Requires NumPy and SciPy.  Without them NetworkX's power
      iteration is used, and values differ from about the sixth decimal.</p>
    </article>

    <article class="metric">
      <h4>local clustering coefficient</h4>
      <p>$$C(v) = \frac{T(v)}{\deg(v) (\deg(v) - 1) / 2}$$</p>
      <p>The share of $v$'s neighbour pairs that are joined.  Unweighted
      (<code>nx.clustering</code>); $0$ when $\deg(v) < 2$.</p>
    </article>

    <article class="metric">
      <h4>triangles</h4>
      <p>$$T(v) = |\{\{u, w\} \subseteq N(v) : \{u, w\} \in E\}|$$</p>
      <p>The joined neighbour pairs of $v$ (<code>nx.triangles</code>).  Each
      triangle is counted at each of its three vertices.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>3. Cast composition</h3>

    <article class="metric">
      <h4>speakers / mutes</h4>
      <p><b>Speaker</b>: named in the <code>@who</code> of at least one
      $\langle\mathrm{sp}\rangle$, whether or not its text survives.
      <b>Mute</b>: never named.</p>
      <p class="note">Every count of this section runs over the characters
      who enter at least one segment, the node set of the full model.  A
      character declared in $\langle\mathrm{listPerson}\rangle$ who enters none
      (a figure whose only stage event is a <code>crossing</code>, &sect;9) is
      not counted.  Under both speaking models mutes are excluded as well.</p>
    </article>

    <article class="metric">
      <h4>individuals / collectives / chorus</h4>
      <p>$\langle\mathrm{person}\rangle$: individual;
      $\langle\mathrm{personGrp}\rangle$: collective.  A chorus is a character
      marked <code>#chorus</code> or <code>#semichorus</code> in its
      $\langle\mathrm{castList}\rangle$ entry; nothing is inferred from ids or
      names.</p>
      <p class="note">Role chips in the tables:
      <span class="chip">individual</span>,
      <span class="chip collective">collective</span>,
      <span class="chip chorus">chorus</span>; muteness adds
      <span class="chip mute">mute</span>.</p>
    </article>

    <article class="metric">
      <h4>male / female / mixed / unspecified</h4>
      <p>From <code>&lt;trait type="sex"&gt;</code>: <code>male</code>,
      <code>female</code>, <code>mixed</code>; <code>irrelevant</code>, any
      other value, or no trait is shown as <em>unspecified</em>.
      <em>mixed</em> is listed only where it occurs.</p>
    </article>

    <article class="metric">
      <h4>human / divine / animal / concept</h4>
      <p>From <code>&lt;trait type="nature"&gt;</code>: <code>human</code>,
      <code>divine</code>, <code>animal</code>;
      <code>personified-abstraction</code> is shown as <em>concept</em>.  Any
      other value, or no trait, is counted as <em>other</em>, listed only
      where it occurs.</p>
    </article>

    <article class="metric">
      <h4>composition ratios (corpus plays table)</h4>
      <p>$$\text{spk/cast} = \frac{|\text{speakers}|}{|\text{speakers}|+|\text{mutes}|}
         \qquad
         \text{col/spk} = \frac{|\text{collective speakers}|}{|\text{speakers}|}
         \qquad
         \text{f}/(\text{f}+\text{m}) = \frac{|\text{female}|}{|\text{female}|+|\text{male}|}$$</p>
      <p>Computed with every <code>partOf</code> group aggregated (&sect;7),
      so a divided chorus counts once, whatever the aggregation toggle.  Under
      the speaking models mutes are excluded, so spk/cast $= 1$.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>4. Speech distribution</h3>

    <article class="metric">
      <h4>words</h4>
      <p>A <b>word</b> is a whitespace-separated token containing at least one
      letter or digit, read from the verse lines ($\langle l \rangle$) of an
      $\langle\mathrm{sp}\rangle$ or, in prose, from its
      $\langle p \rangle$ and $\langle\mathrm{ab}\rangle$ blocks.  An
      $\langle\mathrm{sp}\rangle$ with none of these is read whole.  Not
      counted: $\langle\mathrm{note}\rangle$, $\langle\mathrm{gap}\rangle$,
      $\langle\mathrm{speaker}\rangle$, $\langle\mathrm{stage}\rangle$, and
      text outside the lines or blocks.  Counted: everything else in a line,
      $\langle\mathrm{del}\rangle$ included.  A sign standing alone (&dagger;,
      a spaced dash) is not a word.</p>
      <p><b>Attribution.</b>  A speech's words are credited in full to every
      character in its <code>@who</code>:</p>
      <p>$$W = \sum_{\mathrm{sp}} |\mathrm{@who}(\mathrm{sp})| \cdot
              \mathrm{words}(\mathrm{sp})
            = \sum_{c} w_c$$</p>
      <p>All word figures &mdash; play total $W$, character totals $w_c$,
      segment totals, words on an edge &mdash; follow this rule and so add up.
      $W$ exceeds the words of the text by the repeats of joint speeches.</p>
      <p><b>Speech versus words.</b>  Whether a character speaks is decided by
      the $\langle\mathrm{sp}\rangle$ (speaker status, segment-level casts,
      <code>num_speeches</code>); how much, by words.  A speech whose text is
      lost counts as one speech of $0$ words.  Exception: max simultaneous
      speakers (&sect;5) counts only speeches with words.</p>
      <p><code>num_speeches</code>: the $\langle\mathrm{sp}\rangle$ elements of
      a segment.  No per-character $\langle\mathrm{sp}\rangle$ count is
      reported, since the encoding splits a speech wherever a move or a change
      of addressee falls inside it.</p>
      <p class="note">This section's values depend on the character set only:
      they change with <code>partOf</code> aggregation (merged characters'
      words are summed), not with the segmentation or the network
      model.</p>
    </article>

    <article class="metric">
      <h4>top speaker, top-speaker word share</h4>
      <p>The character with the largest $w_c$, and $w_c / W$.  Tied characters
      are all listed (<code>top_speaker_ids</code>);
      <code>top_speaker_id</code> is the first of them.  The
      speech-concentration table gives $w_c / W$ for each of its rows
      (<em>word share</em>).</p>
    </article>

    <article class="metric">
      <h4>Gini coefficient (words)</h4>
      <p>$$G = \frac{2 \sum_{i=1}^{n} i \cdot v_{(i)}}
              {n \sum_{i=1}^{n} v_{(i)}} - \frac{n + 1}{n}$$</p>
      <p>$v_{(1)} \le \ldots \le v_{(n)}$: the word totals of the $n$
      characters with at least one word.  $G = 0$ when all say the same;
      the maximum is $\frac{n-1}{n}$, which rises with $n$.  Adding or merging
      a minor speaker changes $n$ and can move $G$ noticeably in a small
      cast.</p>
    </article>

    <article class="metric">
      <h4>effective speakers</h4>
      <p>$$\mathrm{ESp} = \frac{1}{\sum_{c} s_c^{\,2}}, \qquad
         s_c = \frac{w_c}{W}$$</p>
      <p>Over the same $n$ characters as $G$.  $\mathrm{ESp} = n$ when all say
      the same, $1$ when one says everything.  The inverse Herfindahl index
      (Laakso &amp; Taagepera 1979).  A speaker with share $\varepsilon$
      changes it by about $2\varepsilon \cdot \mathrm{ESp}$.  The segments
      table gives it for each segment, over the segment's speakers and
      words.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>5. Plot dynamics &mdash; Fischer et al. 2017</h3>

    <article class="metric">
      <h4>segment-change rate</h4>
      <p>$$r_i = \frac{|S_i \mathbin{\triangle} S_{i+1}|}
                       {|S_i \cup S_{i+1}|}$$</p>
      <p>Jaccard distance between consecutive casts under the active model
      ($0$ if both are empty).  $T$, the transitions included, leaves out two:
      out of the first segment if its cast is empty, and into the last
      segment if its cast is empty &mdash; on the stage-direction segmentation
      only if the stage itself is empty there.</p>
      <p><b>Beat chart.</b>  Plots $r_i$ for $i \in T$, with the DCR as a
      dashed line.  The x-axis is the number of the segment the transition
      leaves (an empty first segment counting as $0$) or, with <em>space
      x-axis by word position</em>, the cumulative word count at that
      segment's end.</p>
    </article>

    <article class="metric">
      <h4>drama-change rate (DCR), $\sigma$</h4>
      <p>$$\mathrm{DCR} = \frac{1}{|T|} \sum_{i \in T} r_i, \qquad
         \sigma = \sqrt{\frac{1}{|T|} \sum_{i \in T}
            \left( r_i - \mathrm{DCR} \right)^2}$$</p>
      <p>Mean and population standard deviation of the included change
      rates.</p>
    </article>

    <article class="metric">
      <h4>all-in segment, all-in index</h4>
      <p>The scanned segments are the segments of the active spine, without the
      first if its cast is empty under the active model; $N'$ is their number
      and $S_{\mathrm{tot}}$ the union of their casts.  $j$ is the smallest
      (1-based) position with $\bigcup_{i \le j} S_i = S_{\mathrm{tot}}$:</p>
      <p>$$\text{all-in index} = \frac{j}{N'} \in (0, 1]$$</p>
      <p>The dashboard names segment $j$ by its label.
      <code>metrics.json</code> stores $j - 1$ in <code>all_in_segment</code>
      (0-based over the scanned segments) and the label in
      <code>all_in_segment_label</code>.</p>
    </article>

    <article class="metric">
      <h4>final segment cast share</h4>
      <p>$$\frac{|S_{\mathrm{last}}|}{|S_{\mathrm{tot}}|}$$</p>
      <p>$S_{\mathrm{last}}$: the cast of the last segment whose cast is
      non-empty under the active model.  Called <em>final-scene size</em> by
      Fischer et al. 2017, Fig. 2; here the unit is a segment of the active
      spine.</p>
    </article>

    <article class="metric">
      <h4>max simultaneous speakers</h4>
      <p>$$\max_{1 \le i \le N} \bigl| \bigcup \{\,
            \mathrm{@who}(\mathrm{sp}) : \mathrm{sp} \text{ in segment } i,\
            \mathrm{words}(\mathrm{sp}) > 0 \,\} \bigr|$$</p>
      <p>The most distinct characters given words in one segment.  A
      collective counts as one.</p>
    </article>

    <article class="metric">
      <h4>per-character temporal Gini (tGini)</h4>
      <p>For a character $c$ with at least one word: $\mathbf{v}^{(c)}$ holds
      $c$'s words in each of the $m_c$ segments in which $c$ is in the stage
      cast or speaks, zeros included.  Leading and trailing segments with
      nobody on stage are left out.</p>
      <p>$$\mathrm{tGini}(c) = \frac{2 \sum_{i=1}^{m_c} i \cdot v^{(c)}_{(i)}}
            {m_c \sum_{i=1}^{m_c} v^{(c)}_{(i)}} - \frac{m_c + 1}{m_c}$$</p>
      <p>$0$: $c$ speaks equally in every segment of their presence; the
      maximum $\frac{m_c - 1}{m_c}$: all of $c$'s words in one segment.
      Presence is the stage cast under every model; under the speaking models
      the stage-direction segmentation is the merged one (&sect;9).  Finer
      segmentations give longer vectors.</p>
      <p class="note">The speech-concentration table lists every character
      with at least one word; its <em>speaks / on stage</em> column gives the
      segments with words over $m_c$.  The corpus column <em>top spk
      tGini</em> is the value of <code>top_speaker_id</code>.
      <code>metrics.json</code> and <code>characters.csv</code> carry, per
      character, <code>total_words</code>, <code>speaking_segments</code>,
      <code>n_onstage_segments</code> ($m_c$) and
      <code>temporal_gini</code>.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>6. Corpus charts</h3>

    <article class="metric">
      <h4>scatters</h4>
      <p><b>density &times; order</b>, <b>average degree &times; order</b>,
      <b>DCR &times; $\sigma$</b> (Fischer et al. 2017, Figs. 8&ndash;9) and
      <b>effective speakers &times; average degree</b>: one dot per play,
      under the active segmentation, model and aggregation state.  Effective
      speakers does not change with segmentation or model (&sect;4).  The
      granularity chart below is the exception: it holds two spines
      against each other.</p>
    </article>

    <article class="metric">
      <h4>segment granularity</h4>
      <p>One dot per play: the number of middle-seq segments against
      $n_{\mathrm{sd}} / n_{\mathrm{mid}}$, the mean number of
      stage-direction segments for each middle-seq segment, with the
      median words a stage-direction segment holds in the dot's tone.
      The two spines cut the same text independently rather than one
      nesting inside the other, so the quantity is a ratio of the two
      counts, and a play at 2.5 has middle-seq segments holding two or
      three stage events apiece on average, not every one of them.  Alone among the
      charts it reads two spines at once, so the segmentation tabs do not
      move it; the model and the aggregation do, since both change what
      counts as a segment boundary.  A corpus that lacks either spine does
      not show the panel.</p>
      <p>The ratio is plotted rather than the words a segment holds on
      average because the average is an identity: a segment holds
      $W / n$ words by definition, so a chart of that against $n$ would
      draw the curve $W = \bar{w} \cdot n$ once per play.  Over the eleven
      comedies, whose lengths differ by half while their stage-direction
      counts differ threefold, $\log n$ alone accounts for 90% of the
      variance in $\log \bar{w}$ on that spine.  A play's length cancels
      out of the ratio.  The tone is the median and not the mean because a
      segment's words are badly skewed: <i>Acharnians</i> holds a mean of
      78 words a segment against a median of 34, <i>Frogs</i> 317 against
      161.  Its scale is fixed over every play, model and aggregation
      state, so a tone means the same number of words wherever it is read:
      the power of two nearest the longest median anywhere in the corpus,
      which for the eleven comedies is 128.  A play above it takes the
      darkest tone, and the key says so with a $\ge$.</p>
    </article>

    <article class="metric">
      <h4>plays included</h4>
      <p>The chip selector includes or excludes plays from every panel.  KPI
      ranges and median crosshairs are computed over the included plays only.
      The selection is not saved.</p>
    </article>

    <article class="metric">
      <h4>median crosshair</h4>
      <p>Dashed lines at $x = \mathrm{median}(x_i)$ and
      $y = \mathrm{median}(y_i)$ over the included plays, on every
      scatter.</p>
    </article>

    <article class="metric">
      <h4>labels, highlight</h4>
      <p>Each dot is labelled to its right, or on another side where that
      label would overlap another label, sit nearer another dot, or leave the
      plot.  With more than twenty plays only highlighted plays are labelled.
      A highlight (the dot on a chip) rings the play's dot on every scatter,
      bolds its label, and is named in an exported scatter's caption; it
      changes no value.</p>
    </article>

    <article class="metric">
      <h4>pair-lines (density &times; order)</h4>
      <p>Optional (off by default).  A line joins every two plays whose orders
      differ by at most $5$; its tooltip gives both plays' coordinates and the
      excess $\max/\min - 1$ for density and for average degree.  A line that
      would pass under a third play's dot, or be hidden by its own two dots,
      is drawn as an arc; the curvature carries no value.</p>
    </article>

    <article class="metric">
      <h4>colour by average degree (density &times; order)</h4>
      <p>Optional (off by default).  Dots are coloured by $\langle k \rangle$
      on a reversed viridis scale (darker = higher), linear over
      $[A/4,\ 2A]$; values outside take the end colour.  $A$ is the median
      $\langle k \rangle$ over all plays, segmentations, models and
      aggregation states, rounded to the nearest power of two, so one colour
      means one value in every view.</p>
    </article>

    <article class="metric">
      <h4>beat-chart small multiples</h4>
      <p>One beat chart per play (&sect;5), with the same two x-axis
      options.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>7. <i>partOf</i> aggregation</h3>

    <article class="metric">
      <h4>aggregation toggle</h4>
      <p>One checkbox per group: each character that another is declared
      <code>partOf</code> (<code>&lt;relation name="partOf" active="#X"
      passive="#Y"/&gt;</code>), intermediate groups included.  Each member of
      a checked group is rewritten to its highest checked group in
      <code>sp/@who</code>, <code>sp/@toWhom</code> and
      <code>move/@who</code>, <code>@corresp</code>; members leave the cast
      list; the group takes over their chorus flag; muteness is recomputed.  A
      group leaves the stage only when its last present member does, so a
      split of the group into its own members changes nothing.  Segmentation,
      graphs and metrics then run unchanged.  A variant is precomputed for
      every combination of groups.</p>
    </article>

    <article class="metric">
      <h4>silent parts (speaking cast on play level only)</h4>
      <p>A <code>partOf</code> member never given an
      $\langle\mathrm{sp}\rangle$, whose group is given one, is rewritten to
      the group before the node set is taken; the group is then on stage
      wherever any such part is.  Members that speak are not affected.</p>
      <p class="note">In the Aristophanic corpus this applies only to
      Ecclesiazusae: <code>merosChorouA</code>&ndash;<code>C</code> enter at
      vv. 30, 43, 54 and merge into <code>choros</code> at v. 285.  Under this
      model <code>choros</code> therefore counts as on stage from v. 30; under
      <i>speaking cast on segment level</i> it enters the graph at v. 285,
      where it is first given a speech.  On the stage-direction segmentation this model gives 16
      nodes and 35 edges with or without the aggregation toggle (32 edges
      unaggregated without the rewrite); <i>stage co-presence</i>, which keeps
      the parts, gives 23 nodes and 63 edges, aggregated 20 and 51.</p>
      <p class="ref"><b>partOf relations in this play.</b>
      <span id="aggregation-relations">&mdash;</span></p>
    </article>
  </section>

  <section class="methods-section">
    <h3>8. Node size in the network views</h3>

    <article class="metric">
      <h4>static graph</h4>
      <p>$$r = 3 + 2.8\sqrt{\deg(v)}$$</p>
      <p>Radius in pixels; area roughly proportional to degree.  Tooltips give
      degree, weighted degree, betweenness, closeness and eigenvector
      centrality.</p>
    </article>

    <article class="metric">
      <h4>dynamic graph</h4>
      <p>Size is $\deg(v)$ <b>in the play's graph $G$</b>, by the formula
      above, whichever segment is selected: a node keeps the size it has in
      the static graph, and scrubbing does not alter it.  Two characters on
      stage together therefore differ in size, by what each is in the play
      as a whole.</p>
      <p>Not their degree within the segment, which carries nothing: with
      segment $i$ selected the graph is the clique on $S_i$ (less any
      collective&ndash;part pair, as in $G$), so every character present has
      the same degree $|S_i| - 1$, and a size read off it would say no more
      than the number of nodes already does.  What varies within a segment is
      speech, and the fill carries it: grey where a character stands silent,
      the hatch of &sect;10 where the segment gives them a
      $\langle\mathrm{sp}\rangle$ whose text is not transmitted, and
      otherwise the heatmap's ramp over their words in the segment,</p>
      <p>$$t = \min\Bigl(1, \sqrt{\mathit{words}_v(i) / 4m}\Bigr)$$</p>
      <p>$m$ is the median of $\mathit{words}_u(j)$ over every segment of
      every spine, model and aggregation state of the play in which $u$
      speaks, rounded to a power of two, so a tone means the same number of
      words in all of them.  The frame ends at $4m$ rather than at the
      longest speech, which in these plays is a thousand words and more
      against a median of some seventy, and would leave almost every speech
      in the palest part of the ramp; a speech past $4m$ is drawn at the top
      of it.  Since the scale is a square root, $m$ falls at the middle.  A
      character not on stage in the segment is faded out.  The key stands
      beside the segment's description above the chart, reading
      $0 - m - 4m$, with the two states that are no quantity.</p>
      <p class="note">With no segment selected the panel shows the play
      entire, and the fill is the role, as in the static graph above.</p>
    </article>

    <article class="metric">
      <h4>dynamic graph: size by the degree so far</h4>
      <p>A checkbox in the panel's header, <b>size: degree so far</b>, reads
      the size off the play up to the segment selected instead of the whole
      of it.  Let $G_{\le i}$ be the graph over segments $1 \ldots i$, built
      exactly as $G$ is &mdash; each segment's cast joined into a clique,
      less the pairs a collective forms with its own parts.  Then</p>
      <p>$$r = 3 + 2.8\sqrt{\deg_{G_{\le i}}(v)}$$</p>
      <p>A node therefore grows as the play brings its character together
      with more of the cast, and never shrinks: a partner met is not unmet.
      At the last segment $G_{\le i}$ is $G$, so the sizes end where the
      static graph has them.  Off by default; an exported figure's caption
      records which of the two was in force.</p>
      <p class="note">This is the <i>dynamic cumulative</i> network of
      Labatut &amp; Bost (2019, &sect;5.2.1): the graph for a moment in the
      narrative is built from the narrative up to that moment rather than
      from that moment alone.  Xanthos, Pante, Rochat &amp; Grandjean (DH
      2016) draw Moli&egrave;re this way; Min &amp; Park (CompleNet 2016)
      read plot phases off the degree and strength of such a network.</p>
      <p class="note">A second checkbox, <b>pace: by length</b>, governs
      playback rather than the drawing: with it on, a segment is held on
      screen in proportion to its words instead of for the same time as
      every other, as the timeline strip already gives each segment a
      width in proportion to its words.  A segment's factor is
      $w_i / \bar{w}$, clamped to $[\tfrac14, 4]$ and then divided by the
      mean of the clamped factors, so the slider still reads as the
      average seconds a segment is held and a playthrough takes as long
      either way.  The clamp earns its place on the stage-direction spine,
      where 3% of segments have no words at all and the longest runs to
      nearly ten times its play's mean.</p>

      <p class="note">The third possibility, a window of the last $k$
      segments, is not offered.  A window is a union of cliques, so while
      the same people hold the stage every one of them has met every other
      and all the sizes are equal again: over the eleven comedies a window
      of three stage-direction segments leaves 71% of the frames with one
      size for every node, one of five 51%, and a window wide enough to
      vary (thirteen segments) agrees with the degree in the play at
      $\rho = 0.75$, which is close to drawing that degree in the first
      place.  The cumulative graph leaves 15% of frames flat.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>9. Stage-direction segmentation and the model-specific spine</h3>

    <article class="metric">
      <h4>segment boundaries</h4>
      <p>A $\langle\mathrm{stage}\rangle$ containing at least one
      <code>entrance</code>, <code>exit</code>, <code>onStage</code>,
      <code>merge</code> or <code>split</code> closes the open segment and
      opens a new one; all moves in one $\langle\mathrm{stage}\rangle$ form one
      boundary.  <code>state-change</code> and <code>crossing</code> open no
      segment.  Speeches belong to the segment in which they stand.</p>
      <ul>
        <li>A leading empty <code>&lt;move type="onStage"/&gt;</code> forms
        segment 1 on its own: the empty stage before the play.</li>
        <li>A closing empty <code>onStage</code> after a complete exit opens
        no segment, so the play ends on one empty segment.</li>
        <li>Moves outside any $\langle\mathrm{stage}\rangle$ (a schema
        violation, logged): consecutive ones with no speech between them form
        one boundary.</li>
      </ul>
      <p>A <code>crossing</code> leaves the stage state unchanged; its figure
      joins no cast.  Crossings are counted per segment as
      <code>num_crossings</code> (segments table, <code>segments.csv</code>).</p>
    </article>

    <article class="metric">
      <h4>model-specific spine</h4>
      <p>The boundaries above make the spine of <i>stage co-presence</i>.  The
      two speaking models merge adjacent segments.  A merged segment's stage
      cast is the union of its parts; its speeches, moves and crossings are
      concatenated and its words summed.  Segments are renumbered $1..N$.</p>
      <ul>
        <li><b>speaking cast on play level</b>: adjacent segments with the
        same stage cast within $V$ are merged.  $V$ and $E$ are unchanged;
        segment counts, per-segment series and segment-count weights change,
        word weights do not.</li>
        <li><b>speaking cast on segment level</b>: first, as above; then,
        left to right, each segment so formed is merged into the one before
        if, for every boundary inside the result, no character of $V$ entering
        or leaving there speaks anywhere in the result, and no boundary
        separates an empty from an occupied stage (within $V$).  This can join
        speakers from segments of different cast, adding edges.</li>
      </ul>
      <p>The sequence segmentations are not merged.  Segment $k$ is not the
      same stretch of the play under different models.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>10. Character &times; segment heatmap</h3>

    <article class="metric">
      <h4>cells</h4>
      <p>One row per node of the active graph, one column per segment.</p>
      <ul>
        <li><b>empty</b> &mdash; not in the segment's stage cast;</li>
        <li><b>grey</b> &mdash; in the stage cast, given no
        $\langle\mathrm{sp}\rangle$;</li>
        <li><b>red hatch</b> &mdash; given only speeches whose text is lost
        (e.g. the &Chi;&Omicron;&Rho;&Omicron;&Upsilon; interludes);</li>
        <li><b>red ramp</b> &mdash; words spoken, from <code>#fcbba1</code>
        to <code>#a50f15</code> on the play's own scale (&sect;8): square
        root, ending at four times the median speech-in-a-segment, the same
        scale the dynamic graph tones its nodes by.</li>
      </ul>
      <p>Beside the matrix: the number of cells in each state, and two edge
      counts read off the visible matrix &mdash; pairs coloured together in
      some column (any colour), and pairs red together (both with words, so
      hatched cells do not count).</p>
    </article>

    <article class="metric">
      <h4>row order</h4>
      <ul>
        <li><b>loudest first</b> (default) &mdash; total words,
        descending.</li>
        <li><b>appearance order</b> &mdash; first segment in the stage
        cast.</li>
        <li><b>most stage entrances/exits</b> &mdash; entries into and exits
        from the stage cast along the columns, twice the number of unbroken
        stretches on stage; ties by total words.</li>
        <li><b>alphabetical</b> &mdash; display name.</li>
      </ul>
      <p>Remaining ties: by display name.</p>
    </article>

    <article class="metric">
      <h4>interaction</h4>
      <p>Clicking a cell selects its segment in the dynamic graph, the
      segments table, the timeline and the heatmap.  Under the speaking models
      the mute rows are absent; on the stage-direction segmentation the merged
      spines (&sect;9) give fewer columns.  The ramp does not move with the
      view: a red means the same number of words in every one of them.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>11. Chorus presence chart (corpus dashboard)</h3>

    <article class="metric">
      <h4>cells</h4>
      <p>One row per chorus character (&sect;3) of each included play, one
      cell per segment; states as in &sect;10.  The red ramp is scaled
      against the largest cell over all visible rows, so intensities compare
      across plays.</p>
    </article>

    <article class="metric">
      <h4>x-axis</h4>
      <p>Each play's segments, without leading and trailing segments with
      nobody on stage, fill the full width: the axis is the share of the
      play's segments, so a cell's width differs between plays.</p>
    </article>

    <article class="metric">
      <h4>row order</h4>
      <p>By genre, author, title, then chorus name; alternate (genre, author)
      groups are shaded.  Genre is read from
      <code>&lt;textClass&gt;&lt;catRef scheme="#genre" target="#..."/&gt;</code>;
      without it, from the author's name (Aristophanes, Menander, Plautus,
      Terence: comedy; Aeschylus, Sophocles, Euripides, Seneca: tragedy;
      otherwise <em>other</em>, last).</p>
    </article>

    <article class="metric">
      <h4>controls</h4>
      <p>All corpus panels follow the segmentation tab, the network model and
      the <b>aggregate chorus halves</b> toggle, which switches every play to
      its variant with all <code>partOf</code> groups aggregated (&sect;7).
      Under <i>speaking cast on play level</i> silent parts are absorbed into
      their chorus (&sect;7) and lose their rows.  The composition ratios
      (&sect;3) are always computed aggregated.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>12. DraCor files</h3>

    <article class="metric">
      <h4>input</h4>
      <p>A file is read as a DraCor file when its root is
      <code>&lt;TEI type="dracor"&gt;</code>, its publisher is
      <code>&lt;publisher xml:id="dracor"&gt;</code>, or its header or
      <code>&lt;standOff&gt;</code> links to its DraCor entity
      (<code>https://dracor.org/entity/&hellip;</code>).  It records who speaks in which segment and no stage
      events, so its dashboard has no stage-direction segmentation and one
      network model.  A corpus holds DraCor files or SkeneGraph files, not
      both.</p>
    </article>

    <article class="metric">
      <h4>segments</h4>
      <p>DraCor's own segments, selected as the DraCor API selects them: by
      the play's <code>citeStructure[@unit="scene"]</code>; without one, by the
      corpus rule (GreekDraCor: every
      <code>div[@type="textpart"]</code> whose <code>@subtype</code> names a
      structural part, e.g. <code>episode</code>, <code>choral</code>);
      otherwise by DraCor's fallback on the TEI division levels.  A speech
      belongs to the segment that contains it at any depth: in GreekDraCor
      many stand in metrical subdivisions of a part (strophe, anapests),
      which are not segments.  Speech outside every segment counts towards the
      play's word totals and towards no segment.  A segment nested in another
      is read as a unit of its own, and the outer one resumes after it; DraCor
      counts the inner speeches in both.  The parser logs both cases.  A
      segment is titled as on DraCor, from the <code>&lt;head&gt;</code>s of
      its enclosing divisions and its own; a segment without a head of its
      own adds the stage direction it opens with (GerDraCor's
      <code>location</code> divisions), and one without any head is named
      by its part and line range (GreekDraCor: <i>episode, ll. 1&ndash;95</i>).
      An older GreekDraCor file whose divisions the corpus rule does not
      match is read with DraCor's fallback, its <code>div1</code> level.</p>
      <p>The segments are placed on SkeneGraph's levels, and each level
      notes what DraCor's encoding puts there.  Where DraCor's segments fall
      into two or more enclosing divisions, as scenes into acts, the
      segments are the middle sequences and the divisions the large
      sequences; a segment outside every division is a large sequence of
      its own.  A single enclosing division divides nothing and gives no
      second level.  A play with one level has its segments as middle
      sequences, except in GreekDraCor, whose segments are the structural
      parts (prologue, parodos, episodes, stasima) and therefore the large
      sequences, as in SkeneGraph's own encoding.</p>
    </article>

    <article class="metric">
      <h4>network</h4>
      <p>A segment's cast is the characters given an
      $\langle\mathrm{sp}\rangle$ in it.  Without stage events and mute
      persons the three network models coincide, and $G$ is the co-speaking
      network the DraCor API builds from the same file.  Stage directions
      are not read, including those that name who enters or exits.  Not
      available: the stage-direction segmentation (&sect;9), crossings,
      silent presence in the heatmap (&sect;10) and <i>partOf</i>
      aggregation (&sect;7).</p>
    </article>

    <article class="metric">
      <h4>persons</h4>
      <p>From <code>particDesc/listPerson</code>: a
      <code>personGrp</code> is a collective, <code>@sex</code> gives the sex,
      and a group whose <code>@role</code> contains <code>chorus</code> is a
      chorus.  The play is identified by its DraCor id.  A person whose
      name is the heading of a cast-list group or the bare id, as
      ShakeDraCor has for many minor parts, is named from the
      <code>&lt;speaker&gt;</code> label under which it speaks most often
      (<i>First Servingman</i>).  Where several persons share a label, the
      parts of the id that distinguish them are added (<i>Soldier
      (French Pucelle)</i>), and where these are shared too, a number in
      order of first speech (<i>Messenger (English 2)</i>).  A person who
      speaks only as <i>All</i>, or not at all, is named from the id
      (<code>ATTENDANTS_Ham</code> &rarr; <i>Attendants</i>).
      DraCor records no nature, so the composition by nature is not
      shown.</p>
    </article>
  </section>

  <section class="methods-section">
    <h3>References</h3>
    <ul class="biblio">
      <li>Fischer, F., Göbel, M., Kampkaspar, D., Kittel, C. &amp; Trilcke, P.
        (2017).  <em>Network Dynamics, Plot Analysis: Approaching the
        Progressive Structuration of Literary Texts</em>.  DH 2017 Montréal.
        [<a href="https://dh2017.adho.org/abstracts/071/071.pdf">PDF</a>]</li>
      <li>Laakso, M. &amp; Taagepera, R. (1979).  &ldquo;Effective&rdquo;
        Number of Parties: A Measure with Application to West Europe.
        <em>Comparative Political Studies</em> 12(1), 3&ndash;27.</li>
    </ul>
  </section>
</div>
"""


__all__ = ["methods_panel_html"]
