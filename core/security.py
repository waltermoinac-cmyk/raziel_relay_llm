"""
Security Module - Raziel Relay LLM
═══════════════════════════════════════════════════════════════════════════════

"In the metal brain of a positronic mind, security is not merely a function—
it is the very foundation upon which trust is built. As the Three Laws guide 
a robot's actions, so too must cryptographic principles guide our 
communications."
                                                    - Inspired by Isaac Asimov

The Master Mandate declares: "Security shall be unbreakable, transparent in 
purpose, and servant to humanity's need for trust."

This module implements the RazielSecurity class, guardian of digital sanctity,
wielder of RSA-4096 encryption, and protector of message integrity.
═══════════════════════════════════════════════════════════════════════════════
"""

from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend
import base64
from datetime import datetime
from typing import Tuple, Optional


class RazielSecurity:
    """
    The Guardian of Raziel Relay LLM's Cryptographic Integrity
    
    Like Daneel Olivaw standing watch over humanity's future, this class
    stands guard over the sanctity of our communications. It embodies the
    principle that true security comes not from obscurity, but from 
    mathematical certainty.
    
    The Master Mandate: "Trust is earned through unbreakable promises,
    encoded in the mathematics of public-key cryptography."
    """
    
    def __init__(self):
        """
        Initialize the Security Guardian
        
        "Every beginning is a delicate time." - Frank Herbert
        Yet in the realm of security, we must be bold. We initialize with
        confidence, knowing that our foundation is mathematically sound.
        """
        self.private_key: Optional[rsa.RSAPrivateKey] = None
        self.public_key: Optional[rsa.RSAPublicKey] = None
        self.key_generated_at: Optional[datetime] = None
        
    def generate_keys(self) -> Tuple[bytes, bytes]:
        """
        Generate RSA-4096 Key Pair
        
        "The laws of mathematics are not suggestions—they are the bedrock 
        of reality itself." - Paraphrasing Asimov's Foundation
        
        This method generates an RSA key pair with 4096-bit strength, a 
        fortress that even the most determined adversary would find 
        insurmountable with current technology.
        
        The Master Mandate: "Keys shall be generated with maximum entropy,
        for randomness is the mother of security."
        
        Returns:
            Tuple[bytes, bytes]: (private_key_pem, public_key_pem)
            The private key must be guarded as one guards the First Law.
            The public key may be shared freely, like knowledge itself.
        """
        # Generate the private key with 4096-bit modulus
        # "In strength, there is security; in security, there is trust."
        self.private_key = rsa.generate_private_key(
            public_exponent=65537,  # The standard exponent, proven through time
            key_size=4096,          # Maximum practical security for our era
            backend=default_backend()
        )
        
        # Derive the public key from the private key
        # "From one truth, many may learn; from one key, one may unlock."
        self.public_key = self.private_key.public_key()
        
        # Record the moment of creation, for all security has a timeline
        self.key_generated_at = datetime.now()
        
        # Serialize the private key to PEM format
        # "Even the most complex truths must be expressible in simple form."
        private_pem = self.private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
            # Note: In production, consider using BestAvailableEncryption()
            # "Security upon security, like layers of shielding on a spacecraft."
        )
        
        # Serialize the public key to PEM format
        public_pem = self.public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        
        return private_pem, public_pem
    
    def sign_message(self, message: str) -> str:
        """
        Sign a Message with Digital Signature
        
        "A signature is a promise, a declaration of authenticity that 
        transcends time and space. In the digital realm, cryptography
        makes this promise mathematically verifiable."
        
        The Master Mandate: "Every message of importance must carry the 
        seal of its creator, unforgeable and eternal."
        
        Args:
            message (str): The message to be signed, the truth to be sealed
            
        Returns:
            str: Base64-encoded signature, the cryptographic seal of approval
            
        Raises:
            ValueError: If keys have not been generated
            "One cannot sign without a pen, nor encrypt without a key."
        """
        # First Law of Security: Never attempt cryptographic operations
        # without proper initialization
        if self.private_key is None:
            raise ValueError(
                "Keys must be generated before signing operations. "
                "Like a robot without positronic brain, we cannot function "
                "without our cryptographic foundation."
            )
        
        # Convert the message to bytes
        # "All data, in its purest form, is merely a sequence of bits."
        message_bytes = message.encode('utf-8')
        
        # Create the signature using PSS padding with SHA-256
        # "We choose PSS for its provable security properties,
        # as one chooses the Three Laws for their logical completeness."
        signature = self.private_key.sign(
            message_bytes,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )
        
        # Encode to base64 for easy transmission
        # "Even binary truth must sometimes dress in ASCII garments."
        signature_b64 = base64.b64encode(signature).decode('utf-8')
        
        return signature_b64
    
    def verify_signature(self, message: str, signature_b64: str) -> bool:
        """
        Verify a Digital Signature
        
        "Trust, but verify. In the realm of cryptography, verification
        is not skepticism—it is wisdom." - Adapted from Asimov's teachings
        
        The Master Mandate: "All claims must be verifiable, all signatures
        must be checkable, for trust without verification is faith, and
        science demands evidence."
        
        Args:
            message (str): The original message
            signature_b64 (str): Base64-encoded signature to verify
            
        Returns:
            bool: True if signature is valid, False otherwise
            "Truth or falsehood, one or zero, valid or invalid."
        """
        if self.public_key is None:
            raise ValueError(
                "Keys must be generated before verification operations. "
                "The Master Mandate requires proper initialization."
            )
        
        try:
            # Decode the signature from base64
            signature = base64.b64decode(signature_b64)
            
            # Convert message to bytes
            message_bytes = message.encode('utf-8')
            
            # Attempt to verify the signature
            # "In the attempt lies the truth, in the exception lies the falsehood."
            self.public_key.verify(
                signature,
                message_bytes,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
            
            # If no exception was raised, the signature is valid
            # "Silence is golden, especially in cryptographic verification."
            return True
            
        except Exception:
            # Any exception means the signature is invalid
            # "In the face of mathematical proof, there is no argument."
            return False
    
    def public_key_pem(self) -> str:
        """Return the public key as PEM text, so clients can verify signatures."""
        if self.public_key is None:
            raise ValueError("Keys must be generated or loaded before exporting the public key.")
        return self.public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("ascii")

    def save_keys(self, private_key_path: str = "keys/private_key.pem", 
                  public_key_path: str = "keys/public_key.pem") -> bool:
        """
        Save Keys to Secure Files
        
        "A vault without walls is no vault at all. Keys must be stored
        with the same care they were created."
        
        The Master Mandate: "Persistence ensures continuity. Secure storage
        ensures trust across sessions."
        
        Args:
            private_key_path (str): Path to save the private key
            public_key_path (str): Path to save the public key
            
        Returns:
            bool: True if successful, False otherwise
        """
        import os
        
        if self.private_key is None or self.public_key is None:
            raise ValueError(
                "Keys must be generated before saving. "
                "The Master Mandate requires existence before persistence."
            )
        
        try:
            # Create keys directory if it doesn't exist
            # "Every treasure needs a chamber, every key needs a vault."
            os.makedirs(os.path.dirname(private_key_path), exist_ok=True)
            os.makedirs(os.path.dirname(public_key_path), exist_ok=True)
            
            # Serialize and save private key
            private_pem = self.private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            )
            
            with open(private_key_path, 'wb') as f:
                f.write(private_pem)
            
            # Serialize and save public key
            public_pem = self.public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
            
            with open(public_key_path, 'wb') as f:
                f.write(public_pem)
            
            return True
            
        except Exception as e:
            print(f"Error saving keys: {str(e)}")
            return False
    
    def load_keys(self, private_key_path: str = "keys/private_key.pem",
                  public_key_path: str = "keys/public_key.pem") -> bool:
        """
        Load Keys from Files
        
        "What was stored can be retrieved. What was sealed can be opened
        by those with the proper authority."
        
        The Master Mandate: "Continuity through persistence, identity
        through cryptographic signatures."
        
        Args:
            private_key_path (str): Path to the private key file
            public_key_path (str): Path to the public key file
            
        Returns:
            bool: True if successful, False otherwise
        """
        import os
        
        try:
            if not os.path.exists(private_key_path) or not os.path.exists(public_key_path):
                return False
            
            # Load private key
            # "The first key opens the door to all capabilities."
            with open(private_key_path, 'rb') as f:
                private_pem = f.read()
                self.private_key = serialization.load_pem_private_key(
                    private_pem,
                    password=None,
                    backend=default_backend()
                )
            
            # Load public key
            # "The second key allows others to verify our identity."
            with open(public_key_path, 'rb') as f:
                public_pem = f.read()
                self.public_key = serialization.load_pem_public_key(
                    public_pem,
                    backend=default_backend()
                )
            
            self.key_generated_at = datetime.now()
            return True
            
        except Exception as e:
            print(f"Error loading keys: {str(e)}")
            return False
    
    def get_key_info(self) -> dict:
        """
        Retrieve Information About Current Keys
        
        "Knowledge about our tools is as important as the tools themselves."
        
        Returns:
            dict: Information about the current cryptographic state
        """
        return {
            "keys_generated": self.private_key is not None,
            "key_size": 4096,
            "generation_time": self.key_generated_at.isoformat() if self.key_generated_at else None,
            "algorithm": "RSA",
            "padding_scheme": "PSS",
            "hash_algorithm": "SHA-256",
            "master_mandate": "Security through mathematical certainty"
        }


# "And thus, the guardian stands ready, silent and eternal,
# waiting to protect that which must be protected."
