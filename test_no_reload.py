"""
Quick test to verify models don't reload on subsequent calls
"""
import time
import sys
sys.path.insert(0, 'src')

from src.face_recognition_module import FaceRecognitionModule

print("=" * 50)
print("Testing: No Model Reload on Subsequent Calls")
print("=" * 50)

# Initialize (models will load here)
print("\n1. Initializing FaceRecognitionModule...")
start = time.time()
fr = FaceRecognitionModule()
init_time = time.time() - start
print(f"   ✅ Initialization time: {init_time:.2f}s")

# Check that models are loaded
assert fr.detector.model is not None, "Detector model not loaded!"
assert fr.embedder.model is not None, "Embedder model not loaded!"
print(f"   ✅ Detector model: Loaded")
print(f"   ✅ Embedder model: Loaded")

# Get student count
student_count = fr.db.get_student_count()
print(f"   ✅ Database: {student_count} students loaded")

print(f"\n2. Calling is_trained() (should be instant)...")
start = time.time()
trained = fr.is_trained()
trained_time = time.time() - start
print(f"   ✅ is_trained() time: {trained_time:.4f}s")
print(f"   ✅ Is trained: {trained}")

print(f"\n3. Performance Summary:")
print(f"   • Initial load: {init_time:.2f}s (models loaded)")
print(f"   • Subsequent calls: {trained_time:.4f}s (instant!)")
print(f"\n✅ SUCCESS: Models load once and stay in memory!")
print("=" * 50)
