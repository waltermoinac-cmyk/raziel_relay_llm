"""
Test Integrated Logic - Validación de Sistema Tri-Modelo
═══════════════════════════════════════════════════════════════════════════════
"When three minds work in harmony, wisdom multiplies."
— Engineering Protocols, Raziel Relay LLM

Este script valida la integración completa de:
- Gemini (Sefer Raziel context)
- GPT-4o (Response construction)
- Claude (Optional enhancement via AnthropicAdapter)
═══════════════════════════════════════════════════════════════════════════════
"""

import sys
import json
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

print("═" * 80)
print("TEST DE INTEGRACIÓN: RAZIEL RELAY LLM TRI-MODELO")
print("═" * 80)
print()

# PASO 1: Importar RazielLogic
print("[PASO 1] Importando RazielLogic...")
try:
    from core.logic import RazielLogic
    print("[OK] RazielLogic importado correctamente")
    print()
except ImportError as e:
    print(f"[FAIL] Error importando RazielLogic: {e}")
    sys.exit(1)

# PASO 2: Inicializar con Claude habilitado
print("[PASO 2] Inicializando RazielLogic con Claude habilitado...")
print("  (Esto intentará cargar Gemini, GPT-4o y Claude)")
print()

try:
    raziel = RazielLogic(enable_claude=True)
    print("[OK] RazielLogic inicializado")
    print()
except Exception as e:
    print(f"[FAIL] Error inicializando: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# PASO 3: Verificar status del sistema
print("[PASO 3] Verificando status del sistema...")
try:
    status = raziel.get_status()
    print()
    print("Status del Sistema:")
    print(f"  - Status general: {status['status']}")
    print(f"  - Gemini activo: {status['gemini_active']}")
    print(f"  - GPT-4o activo: {status['gpt4o_active']}")
    print(f"  - Claude habilitado: {status['claude_enabled']}")
    print(f"  - Claude disponible: {status['claude_available']}")
    
    if 'claude_details' in status:
        print(f"  - Modelo Claude: {status['claude_details']['model']}")
        print(f"  - Modelos disponibles: {status['claude_details']['models_available']}")
        print(f"  - Status Claude: {status['claude_details']['status']}")
    
    print(f"  - Workflow ready: {status['workflow_ready']}")
    print(f"  - Uptime: {status['uptime']}")
    print()
    
except Exception as e:
    print(f"[FAIL] Error obteniendo status: {e}")
    import traceback
    traceback.print_exc()

# PASO 4: Test de procesamiento
print("[PASO 4] Probando procesamiento con mensaje de prueba...")
print()

test_message = "¿Cuál es la sabiduría del Libro de Raziel sobre el equilibrio?"

print(f"Mensaje de prueba: '{test_message}'")
print()
print("Procesando a través del workflow completo:")
print("  Gemini → GPT-4o → Claude → Verificación")
print()

try:
    result = raziel.process(test_message)
    
    print("═" * 80)
    print("RESULTADO DEL PROCESAMIENTO")
    print("═" * 80)
    print()
    
    print(f"Status: {result['status']}")
    print()
    
    print("Sefer Raziel Context (Gemini):")
    print(f"  {result['sefer_context']}")
    print()
    
    print("Respuesta Final:")
    print(f"  {result['response']}")
    print()
    
    print("Claude Enhancement:")
    print(f"  {result['claude_enhancement']}")
    print()
    
    print(f"Mandate Check: {result['mandate_check']}")
    print(f"Timestamp: {result['timestamp']}")
    print()
    
except Exception as e:
    print(f"[FAIL] Error durante procesamiento: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# REPORTE FINAL
print("═" * 80)
print("REPORTE FINAL")
print("═" * 80)
print()

if result['status'] == 'success':
    print("[OK] TEST EXITOSO")
    print()
    print("Conclusiones:")
    print("  1. RazielLogic se inicializó correctamente")
    
    if status['gemini_active']:
        print("  2. Gemini está operacional y extrayendo contexto")
    else:
        print("  2. Gemini no disponible (usando fallback)")
    
    if status['gpt4o_active']:
        print("  3. GPT-4o está operacional y construyendo respuestas")
    else:
        print("  3. GPT-4o no disponible (usando fallback)")
    
    if status['claude_available']:
        print(f"  4. Claude está operacional ({status.get('claude_details', {}).get('model')})")
        print("  5. Sistema tri-modelo completamente funcional")
    else:
        print("  4. Claude no disponible (sistema funciona en modo dual)")
        print("  5. Sistema operando con Gemini + GPT-4o")
    
    print()
    print("[OK] RAZIEL RELAY LLM TRI-MODELO VALIDADO")
else:
    print("[WARN] TEST CON ADVERTENCIAS")
    print()
    print(f"  Error: {result.get('error', 'Unknown')}")

print()
print("═" * 80)
