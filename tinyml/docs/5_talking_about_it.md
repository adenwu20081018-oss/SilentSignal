# Talking about this project

Learn the reasons, not the words. You should be able to defend each choice in your own way.

**In 20 seconds.** "SilentSignal turns door knocks and doorbells into light and vibration for people who are hard of hearing. My first version used hand-written rules and had too many false alerts. I measured that, then added a small neural network that runs on the same chip with no internet, and compared both on the same recordings."

**Why AI, if the rules worked?** The rules raised many false alerts. Footsteps and dropped objects share features with knocks, and it is hard to write a rule for each one.

**Why not send audio to the cloud?** Privacy, no Wi-Fi needed, and it keeps working if the internet goes down.

**How did you avoid fooling yourself?** Each clip was scored only by a model that had not heard it, and recordings of the same chime stayed together. An automatic check even caught public clips from the same source that would have leaked.

**What went wrong?** The first network was worse than the rules at doorbells. Its pitch bands were too coarse, so I added two tone measurements based on the original algorithm.

**What are the limits?** Few recordings, mostly from a phone. Only 12 doorbell clips. Say this before you are asked.

**Why such a small network?** With little data a large one memorises instead of learning. About 5,500 parameters is also tiny for the chip.

**Be open about help.** If you used AI tools for parts of the code, say so, and explain what you decided, tested and learned. Being able to explain every step is what counts.

## Words worth knowing

- **Precision:** when it says "knock", how often is it right?
- **Recall:** of all real knocks, how many did it catch?
- **F1:** one number that balances the two.
- **Overfitting:** doing well on practice examples and badly on new ones.
- **Data leakage:** test examples sneaking into training, which makes scores look too good.
- **Quantization:** storing numbers in fewer bits.
- **Inference:** running a trained model.
