# The soft-decision outer code of profile v6

This note explains the code in `src/georf/coding/nbldpc.py`, why it has the shape it has, and how the receiver feeds it. The decision is recorded in [ADR-0008](../architecture/decisions/0008-profile-v6-soft-decision-outer-code.md). Measured results are in [WIRE-PROFILES.md](../architecture/WIRE-PROFILES.md). Reference numbers point to [REFERENCES.md](REFERENCES.md).

Nothing here is new coding theory. The ingredients are standard: low-density parity-check codes over GF(q) [R26], decoding with a fast transform [R27, R31], a repeat-accumulate parity structure [R30] and progressive edge growth [R29].

## 1. The inner codebook is a 256-ary channel

Profiles v4 to v6 send each byte as one of 256 codewords of 15 symbols on 5-PSK. For white noise, a received block r and a codeword c of energy E, at gain a and noise variance N0,

> log P(r | c) = (2 Re⟨a c, r⟩ − |a|² E) / N0 + constant.

So the inner decoder's 256 correlations are, after scaling, the exact likelihood of each byte value. A code over GF(256) takes those as its input directly. A binary code would first have to reduce them to eight bit likelihoods, which discards information unless the reduction is iterated with the decoder.

What this channel can carry is the mutual information between a uniformly chosen codeword and its observation, computed as in [R32] for a fixed signal set. `research/results/inner_capacity.json` gives it by Monte Carlo:

| Es/N0 | Inner codebook, bit per symbol | Unconstrained, bit per symbol | Largest outer rate | Hard-decision byte error rate |
|---:|---:|---:|---:|---:|
| −6 dB | 0.303 | 0.323 | 0.57 | 58 % |
| −5 dB | 0.357 | 0.396 | 0.67 | 47 % |
| −4 dB | 0.410 | 0.483 | 0.77 | 34 % |
| −3 dB | 0.456 | 0.586 | 0.86 | 23 % |
| −2 dB | 0.493 | 0.706 | 0.92 | 12 % |
| 0 dB | 0.528 | 1.000 | 0.99 | 1.9 % |

The codebook cannot carry more than 8/15 = 0.533 bit per symbol, so it falls away from the unconstrained capacity above about −4 dB. An outer rate of 3/4 is supported down to about −4.2 dB. That is the limit for any outer code over this inner code, and it is 0.8 dB above the Shannon limit for the same rate, −4.96 dB.

## 2. The code

For a block of k information bytes there are m = max(16, ⌈k/3⌉) parity bytes and m checks. The parity-check matrix is H = [A | T] over GF(256) with field polynomial 0x11D.

- **T is a staircase.** Check c contains parity byte c and parity byte c − 1. Given the information bytes, the parity bytes follow one after another, so encoding is a single pass. This is the accumulator of a repeat-accumulate code [R30].
- **A has three entries per column.** Each information byte is in three checks. They are chosen one byte at a time by progressive edge growth [R29]: the first is a check holding the fewest information bytes so far; each further one is a check as far as possible, in the graph built so far, from those already chosen. Two checks are adjacent in that graph when they share a byte, staircase included.
- **Coefficients.** The entry for the t-th byte of check c, counting its own parity byte, the previous parity byte and then its information bytes in order, is α^(37t + 11c). The coefficients in one check are distinct. They are not optimized.

Long blocks have rate 3/4. Blocks of fewer than 48 bytes keep 16 checks and so have a lower rate, which short codes need.

The construction is deterministic and uses integers only. Ties are broken by a fixed multiplicative hash of the check index. All of it is part of the wire format; the test suite pins three codes by digest.

## 3. Why three checks and not two

Over large fields the best decoding thresholds belong to codes with two checks per symbol [R26, R28], and regular codes of that kind are known to perform well at low rates [R28]. At rate 3/4 they have a weakness that is easy to see.

With two checks per symbol, draw the checks as vertices and the symbols as edges. A set of symbols supports a codeword when the checks it touches can all be satisfied. Take two cycles that share a path. That subgraph has one more edge than it has vertices, so its homogeneous system has one more unknown than it has equations, and a nonzero solution always exists, whatever the coefficients. In a dense graph the smallest such subgraph is not much larger than the shortest cycle.

A 260-byte block at rate 3/4 has 87 checks, all but the two end ones of degree 8. By the Moore bound, a graph of girth 6 in which every vertex has degree 8 needs at least 114 vertices, so cycles of length 5 or less, and with them codewords of weight below ten, are to be expected. Lower rates give sparser graphs and larger girth, but a rate near 1/2 would put the working point below the level at which the preamble can be found.

With three checks per information byte, a set of w bytes touches at most 1.5w checks if every check is to see at least two of them, and a codeword made of information bytes alone exists for every choice of coefficients only when there are fewer checks than bytes. Progressive edge growth pushes such dense clusters to large w. Codewords that use the staircase must run along it from one disturbed check to another, and the placement keeps the three checks of a byte far apart.

No minimum distance has been computed for any of these codes. The claim is only that the obvious low-weight family is gone, and that a prototype comparison found wrong codewords with two checks and none with three. See the decision record for what that comparison was and was not.

A less obvious family remains, and it bounds the distance. Take two information bytes whose three checks pair off into neighbours on the staircase: checks a and a + 1, b and b + 1, c and c + 1. The parity byte between each pair can absorb what the two information bytes leave in its two checks, provided the same ratio of the two byte values works for all three pairs. That is two conditions on the coefficients, and where they hold there is a codeword of weight 5: two information bytes and three parity bytes. An exact search over all codewords with one or two nonzero information bytes (`research/results/low_weight_codewords.json`) finds one such codeword in the 260-byte code and two in the 1028-byte code, and nothing lighter. For the 260-byte code it is information bytes 79 and 235, in checks 19, 48, 82 and 18, 47, 81, with parity bytes 18, 47 and 81. Searched up to three nonzero information bytes, the 8-byte header code has two codewords of weight 7 and the 20-byte code three of weight 6.

So the minimum distance of the payload codes is at most 5. The coefficients α^(37t + 11c) were not chosen with these conditions in mind; coefficients that break them would remove this family, in a new profile.

## 4. Decoding

Each byte carries a probability vector over the 256 field values. A check ∑ hᵢ xᵢ = 0 is a statement about a sum in the additive group of the field, which is the group of 8-bit words under XOR. The distribution of a sum of independent terms is the convolution of their distributions, and the Walsh–Hadamard transform turns that convolution into a product [R27, R31]. One iteration is:

1. For every edge, permute the byte's vector by the edge coefficient, so that it describes h·x, and transform it.
2. For every check and every edge of it, multiply the transforms of the other edges, transform back and undo the permutation.
3. For every byte and every edge of it, multiply the channel likelihood by the messages from its other checks.

The decoder stops as soon as the most probable values satisfy every check, and gives up after 40 iterations. It is not a maximum-likelihood decoder. When it gives up, the block is reported as failed. When it stops, the result is a codeword, but not necessarily the transmitted one; the frame's CRC-32 is the last line of detection.

## 5. Scaling the likelihoods

The formula in section 1 needs the gain and the noise variance. The preamble gives the gain from 127 symbols, which at −3 dB is good to about 10 % in amplitude. The receiver refines both from the data: treating the transmitted codewords as unknown, it alternates between computing their posterior weights and re-estimating amplitude and noise variance from those weights. This is expectation-maximization for the mixture of 256 hypotheses per block. Five steps are used, on each outer block separately.

## 6. Tracking with soft decisions

The carrier and timing loops used to take the best codeword of each block as their reference. At −3 dB that codeword is wrong more than one time in five, and the first measurements of this code through the full receiver showed frames lost to carrier cycle slips, with the loop phase running off to π.

The loops now use every codeword, weighted by its likelihood. The phase error is the imaginary part of the weighted correlation, divided by the weighted energy, and the timing detector uses the weighted mean of the reference blocks in place of a single reference. When one codeword dominates this is the old detector. When several compete, their contributions partly cancel and the loop moves less, which is what an estimator should do with poor evidence. The weights use a noise variance taken from the acquisition statistic.

One weakness remained. The preamble gives the carrier frequency to within a standard deviation of about 4×10⁻⁴ cycles per symbol at −3 dB, by the Cramér–Rao bound for a tone of 127 samples. In a few frames in a hundred the error is twice that, the phase runs away over the first blocks before the loop has pulled in, and the header is lost. The receiver therefore starts five trackers, at the estimate and at one and two standard deviations either side, runs each over the first 16 data blocks, and continues with the one under which those blocks are most likely.

## 7. What is not known

- The minimum distance. It is at most 5 for the payload codes and at most 7 for the header code (section 3); codewords with more than two or three nonzero information bytes have not been searched.
- The error floor below about 10⁻⁴ per frame. Above the working point no decoder settled on a wrong codeword in 132,000 frames with ideal synchronization, in 132,000 through the full receiver, or in 162,000 blocks with one known fade per byte (`error_floor.json`, `receiver_error_floor.json` and `codeword_fading.json` in `research/results/`). The light codewords say a floor exists below that.
- How to keep short blocks from settling on a wrong codeword when the signal is too weak to decode. At −5 dB and below about two 16-byte frames in 10,000 do, and only the frame magic and the CRC-32 reject them (`research/results/weak_signal.json`).
- Whether the coefficients or the degree profile can be improved. Neither was optimized.
- Behaviour in fading that changes within a frame, or with bursts, through the real receiver. There is no interleaver and no channel estimate beyond one gain per outer block. With one gain per frame the code loses the frames in outage and no others; with one known gain per byte it needs about 1 dB mean Es/N0.
- Behaviour with a real oscillator. The tracking results are for constant offsets in simulation.
