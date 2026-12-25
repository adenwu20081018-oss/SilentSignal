"""The neural network: a small depthwise-separable CNN (DS-CNN)."""
import tensorflow as tf
import config as C

L = tf.keras.layers


def build(seed=0, batch=None):
    tf.keras.utils.set_random_seed(seed)
    reg = tf.keras.regularizers.L2(1e-4)
    # Shape: (time, 1, features). Filters slide along TIME and see every pitch at once.
    x = inp = L.Input((C.N_FRAMES, 1, C.N_FEAT), batch_size=batch, name="sound")
    x = L.Conv2D(24, (5, 1), activation="relu", kernel_regularizer=reg, name="conv_80ms")(x)
    x = L.MaxPooling2D((2, 1), name="halve_time")(x)
    for i, width in enumerate((32, 32), 1):
        x = L.DepthwiseConv2D((5, 1), padding="same", name=f"depthwise_{i}")(x)
        x = L.Conv2D(width, 1, activation="relu", kernel_regularizer=reg, name=f"pointwise_{i}")(x)
    steps = x.shape[1]
    loudest = L.MaxPooling2D((steps, 1), name="strongest_moment")(x)
    average = L.AveragePooling2D((steps, 1), name="average_over_time")(x)
    x = L.Concatenate(name="join")([loudest, average])
    x = L.Reshape((64,), name="flatten")(x)
    x = L.Dropout(0.3, name="dropout")(x)
    out = L.Dense(len(C.CLASSES), activation="softmax", name="class")(x)
    return tf.keras.Model(inp, out, name="silentsignal_dscnn")
