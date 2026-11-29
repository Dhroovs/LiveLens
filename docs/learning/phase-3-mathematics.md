# Phase 3 mathematics

| Concept | Formula or intuition | LiveLens use |
| --- | --- | --- |
| Logistic function | The sigmoid is 1 divided by 1 plus e raised to the negative logit. It maps real numbers to 0–1. | GoEmotions applies a separate sigmoid to each emotion logit in `ai/models.py`. |
| TF-IDF | Raise term weight with frequency in a document and lower it when the term appears in many training documents. | `ai/training.py` fits a smoothed IDF and log-scaled term frequency inside each cross-validation fold. |
| Cross-entropy | For one labelled example it is the negative log probability of the correct class. | BERT-tiny training in `ai/experiments.py` uses it for both optimization and validation. |
| Gradient descent | Update parameters in the direction opposite the derivative of the loss. | AdamW estimates scaled gradient steps and weight decay in `ai/experiments.py`. |
| Softmax | Exponentiate each class logit and divide by the sum of exponentials. Subtract the largest logit for stability. | Cardiff sentiment and the ONNX head use a three-way softmax. |
| Precision | True positives divided by predicted positives. | The held-out report uses one-vs-rest precision per class. |
| Recall | True positives divided by actual positives. | Low recall for a class identifies coverage problems even when overall accuracy is higher. |
| F1 | Two times precision times recall divided by their sum. | Macro F1 averages F1 equally across the three classes and drives classical model selection through CV. |
| Cosine similarity | Dot product divided by the two vector norms. | pgvector uses cosine distance, equal to one minus cosine similarity. Sentence Transformers normalizes vectors. |
| Euclidean distance | Square root of the sum of squared coordinate differences. | K-means in `ai/analytics.py` represents clusters by centers and ranks representative vectors by distance. |
| Attention | Softmax of scaled query–key dot products weights value vectors. Divide logits by the square root of key dimension. | Transformer encoders internalize context. LiveLens does not interpret attention weights as causal evidence. |
| Z-score | Observed value minus reference mean divided by reference standard deviation. | The controlled anomaly demo uses a threshold of three absolute standard deviations and a floor for zero variance. |
| MAE | Average absolute forecast error. | Compare historical count baselines in `ai/analytics.py`. |
| RMSE | Square root of averaged squared forecast errors. | Compare forecasts while emphasizing larger errors. |
| Expected calibration error | Weighted mean absolute gap between average confidence and empirical accuracy within confidence bins. | Compare raw and temperature-scaled outputs on the held-out split. |
| Multiclass Brier score | Average sum of squared differences between the probability vector and the one-hot true label. | It scores the complete probability distribution in `ai/training.py`. |

Example with 8 correct negative predictions, 2 incorrect negative predictions and 4 missed negatives. Precision is 8/10 and recall is 8/12. F1 is approximately 0.727. If neutral and positive F1 are different, macro F1 averages the three scores without weighting by support.

If two 384-dimensional vectors are L2-normalized, their cosine similarity is their dot product. Equal vectors score 1 and orthogonal vectors score 0. Model revision and topic filters must be applied before treating the ranking as meaningful.
