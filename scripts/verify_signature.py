"""
Verify RSA-4096 Signature of Report
"""

from core.security import RazielSecurity

def verify_report_signature(filename: str):
    """Verify signature of a signed report"""
    
    # Load security module
    security = RazielSecurity()
    security.load_keys()
    
    # Read the report file
    with open(filename, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Split content and signature
    if "DIGITAL SIGNATURE (RSA-4096 / SHA-256):" in content:
        parts = content.split("DIGITAL SIGNATURE (RSA-4096 / SHA-256):")
        message = parts[0]
        
        # Extract signature from the signature block
        sig_section = parts[1]
        lines = sig_section.split('\n')
        signature = ""
        for line in lines:
            if line.strip() and not line.startswith('─') and not line.startswith('Signature Verification') and not line.startswith('Timestamp') and not line.startswith('This document'):
                signature += line.strip()
        
        # Verify
        is_valid = security.verify_signature(message.strip(), signature)
        
        print("\n" + "═" * 80)
        print("SIGNATURE VERIFICATION REPORT")
        print("═" * 80)
        print(f"File: {filename}")
        print(f"Algorithm: RSA-4096 with SHA-256")
        print(f"Message length: {len(message)} characters")
        print(f"Signature length: {len(signature)} characters")
        print("─" * 80)
        if is_valid:
            print("[OK] SIGNATURE VALID")
            print("[OK] Document authenticity CONFIRMED")
            print("[OK] Content integrity VERIFIED")
            print("[OK] Signed by: Raziel Relay LLM")
        else:
            print("[FAIL] SIGNATURE INVALID")
            print("[FAIL] Document may have been tampered with")
            print("[FAIL] Or signature extraction failed")
        print("═" * 80 + "\n")
        
        return is_valid
    else:
        print("No signature found in file")
        return False

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        filename = sys.argv[1]
    else:
        filename = "EPISTEMIC_ANALYSIS_CONSCIOUSNESS_20260330_133148.txt"
    
    verify_report_signature(filename)
