
import base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

# Generate a VAPID key pair
private_key = ec.generate_private_key(ec.SECP256R1())
public_key = private_key.public_key()

# Convert private key to URL-safe Base64
private_number = private_key.private_numbers().private_value
private_bytes = private_number.to_bytes(32, "big")

private_key_base64 = base64.urlsafe_b64encode(
    private_bytes
).decode("utf-8").rstrip("=")

# Convert public key to uncompressed X9.62 format
public_bytes = public_key.public_bytes(
    encoding=serialization.Encoding.X962,
    format=serialization.PublicFormat.UncompressedPoint
)

public_key_base64 = base64.urlsafe_b64encode(
    public_bytes
).decode("utf-8").rstrip("=")

print("\nVAPID KEYS GENERATED SUCCESSFULLY")
print("\nPUBLIC KEY:")
print(public_key_base64)

print("\nPRIVATE KEY:")
print(private_key_base64)
