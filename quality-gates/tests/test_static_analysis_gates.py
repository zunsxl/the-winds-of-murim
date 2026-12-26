"""Comprehensive deterministic tests for the UE5 C++ Safety Gate and Python Quality Gate.

Covers positive and negative test cases for UE-1..UE-7 and PY-1..PY-5, waiver support,
shared context (`ctx`) caching, CLI `main()` execution, diff-mode validation, and
real-repository PASS verification (0 CRITICAL / 0 HIGH false positives).
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
if str(GATES_ROOT) not in sys.path:
    sys.path.insert(0, str(GATES_ROOT))

from gates.common import EXIT_BLOCKED, EXIT_FAIL, EXIT_PASS, extract_cpp_methods, strip_cpp_comments_and_strings
from gates.python_quality_gate import main as py_main
from gates.python_quality_gate import run_python_quality_gate
from gates.scan_context import ScanContext
from gates.ue5_cpp_safety_gate import main as ue_main
from gates.ue5_cpp_safety_gate import run_ue5_cpp_safety_gate


def _write(repo: Path, rel: str, text: str) -> Path:
    fp = repo / rel
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(text, encoding="utf-8")
    return fp


_SHARED_REAL_REPO_CTX: ScanContext | None = None


def _get_shared_repo_ctx() -> ScanContext:
    global _SHARED_REAL_REPO_CTX
    if _SHARED_REAL_REPO_CTX is None:
        _SHARED_REAL_REPO_CTX = ScanContext(REPO_ROOT)
    return _SHARED_REAL_REPO_CTX


class _SpyContext:
    """Minimal duck-typed cache context to verify ctx integration without coupling to Wave 2."""

    def __init__(self) -> None:
        self.read_calls: List[Path] = []
        self.strip_calls: List[Path] = []
        self.method_calls: List[Path] = []

    def read_text(self, fp: Path) -> str:
        self.read_calls.append(fp)
        return fp.read_text(encoding="utf-8", errors="replace")

    def strip_cpp(self, fp: Path) -> str:
        self.strip_calls.append(fp)
        return strip_cpp_comments_and_strings(self.read_text(fp))

    def cpp_methods(self, fp: Path):
        self.method_calls.append(fp)
        return extract_cpp_methods(self.read_text(fp))


# ===========================================================================
# Gate 1: UE5 C++ Safety & Hygiene Gate (UE-1 .. UE-7)
# ===========================================================================

class TestUe5CppSafetyGate(unittest.TestCase):
    """Positive & negative coverage for UE-1 .. UE-7."""

    # --- UE-1: UHT .generated.h, include guards, GENERATED_BODY() ---

    def test_ue1_positive_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Missing include guard + missing .generated.h + missing GENERATED_BODY()
            _write(
                repo,
                "Source/MurimGame/Public/BrokenActor.h",
                """#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

UCLASS()
class MURIMGAME_API ABrokenActor : public AActor
{
public:
    void Tick(float Dt);
};
""",
            )
            # .generated.h is NOT the last #include
            _write(
                repo,
                "Source/MurimGame/Public/BadOrder.h",
                """#pragma once
#include "CoreMinimal.h"
#include "BadOrder.generated.h"
#include "Engine/World.h"

USTRUCT()
struct FBadOrderStruct
{
    GENERATED_BODY()
    int32 Value = 0;
};
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue1 = [f for f in report.findings if f.check_id == "UE-1"]
            self.assertTrue(all(f.severity == "CRITICAL" for f in ue1))
            msgs = "\n".join(f.message for f in ue1)
            self.assertIn("#pragma once", msgs)
            self.assertIn("BrokenActor.generated.h", msgs)
            self.assertIn("GENERATED_BODY()", msgs)
            self.assertIn("must be the last `#include`", msgs)

    def test_ue1_negative_clean_headers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Non-UHT header with #ifndef guard
            _write(
                repo,
                "Source/MurimCore/Public/PlainMath.h",
                """#ifndef MURIM_PLAIN_MATH_H
#define MURIM_PLAIN_MATH_H
#include "CoreMinimal.h"
struct FPlainMath { static int32 Add(int32 A, int32 B) { return A + B; } };
#endif
""",
            )
            # Valid UCLASS + USTRUCT + commented #include after .generated.h
            _write(
                repo,
                "Source/MurimGame/Public/GoodActor.h",
                """#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GoodActor.generated.h"
// #include "NotARealInclude.h"

USTRUCT()
struct FGoodData
{
    GENERATED_USTRUCT_BODY()
    int32 Count = 0;
};

UCLASS()
class MURIMGAME_API AGoodActor : public AActor
{
    GENERATED_BODY()
};
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_PASS)
            self.assertEqual([f for f in report.findings if f.check_id == "UE-1"], [])

    # --- UE-2: Unmanaged UObject* / TObjectPtr GC hazards ---

    def test_ue2_positive_gc_hazards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Public/LeakyWidget.h",
                """#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "LeakyWidget.generated.h"

class AActor;
class UBorder;
class UWorld;

USTRUCT()
struct FLeakyHolder
{
    GENERATED_BODY()

    TMap<FName, TObjectPtr<UBorder>> UnmanagedMap;
};

UCLASS()
class MURIMGAME_API ULeakyWidget : public UUserWidget
{
    GENERATED_BODY()

public:
    AActor* RawActor = nullptr;
    TObjectPtr<UBorder> RawObjPtr{nullptr};
    TArray<UWorld*> WorldList;
    class UStaticMeshComponent* ElaboratedMesh = nullptr;
    const UDataAsset* ConstConfig = nullptr;
};
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue2 = [f for f in report.findings if f.check_id == "UE-2"]
            self.assertEqual(len(ue2), 6)
            self.assertTrue(all(f.severity == "CRITICAL" for f in ue2))
            msgs = "\n".join(f.message for f in ue2)
            self.assertIn("UStaticMeshComponent*", msgs)
            self.assertIn("UDataAsset*", msgs)

    def test_ue2_negative_safe_declarations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Public/SafeWidget.h",
                """#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "SafeWidget.generated.h"

class AActor;
class UBorder;
class UWorld;

UCLASS()
class MURIMGAME_API USafeWidget : public UUserWidget
{
    GENERATED_BODY()

public:
    // Multi-line function declaration with UObject* params must not trigger UE-2
    static AActor* HelperFunc(
        UWorld* World,
        UBorder* Border,
        const AActor* Other);

    AActor* GetOwnerActor() const { return WeakActor.Get(); }

    UPROPERTY()
    TObjectPtr<UBorder> ManagedBorder = nullptr;

    UPROPERTY(Transient)
    AActor* ManagedActor = nullptr;

    UPROPERTY()
    TArray<TObjectPtr<UBorder>> ManagedBorders;

    TWeakObjectPtr<AActor> WeakActor;
    TSoftObjectPtr<UBorder> SoftBorder;
    TSubclassOf<AActor> ActorClass;
    TArray<TWeakObjectPtr<AActor>> WeakActors;
    TFunction<void(AActor*)> OnActorCallback;
    TUniqueFunction<void(UWorld*)> OnWorldCallback;
    TFunctionRef<void(UBorder*)> OnBorderRef;
    TDelegate<void(AActor*)> ActorDelegate;
    TMulticastDelegate<void(AActor*)> MultiActorDelegate;
    std::function<void(UObject*)> StdCallback;
    class UForwardDeclared;
    static UWorld* GlobalWorld;
    static const UBorder* StaticConstBorder;
    FString* RawNonUObject = nullptr;
};
""",
            )
            # MurimCore headers are excluded from UE-2
            _write(
                repo,
                "Source/MurimCore/Public/CoreHeader.h",
                """#pragma once
#include "CoreHeader.generated.h"
USTRUCT()
struct FCoreStruct
{
    GENERATED_BODY()
    UObject* IgnoredInCore = nullptr;
};
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_PASS)
            self.assertEqual([f for f in report.findings if f.check_id == "UE-2"], [])

    def test_ue2_catches_const_pointer_to_uobject(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Public/ConstPtrHolder.h",
                """#pragma once
#include "CoreMinimal.h"
#include "ConstPtrHolder.generated.h"

class UObject;
class AActor;

UCLASS()
class MURIMGAME_API UConstPtrHolder : public UObject
{
    GENERATED_BODY()

public:
    UObject* const Ptr = nullptr;
    AActor* const ActorPtr = nullptr;
};
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue2 = [f for f in report.findings if f.check_id == "UE-2"]
            self.assertEqual(len(ue2), 2, report.to_markdown())
            self.assertTrue(all(f.severity == "CRITICAL" for f in ue2))
            msgs = "\n".join(f.message for f in ue2)
            self.assertIn("UObject* const Ptr", msgs)
            self.assertIn("AActor* const ActorPtr", msgs)

    # --- UE-3: Unchecked Cast<T>(...)-> ---

    def test_ue3_positive_and_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Private/BadCast.cpp",
                """void DoBad(UObject* Obj)
{
    Cast<AActor>(Obj)->Destroy();
    Cast<AActor>(Obj->GetOuter())->GetName();
}
""",
            )
            _write(
                repo,
                "Source/MurimGame/Private/GoodCast.cpp",
                """void DoGood(UObject* Obj)
{
    CastChecked<AActor>(Obj)->Destroy();
    if (AActor* Actor = Cast<AActor>(Obj))
    {
        Actor->Destroy();
    }
    // Cast<AActor>(Obj)->Destroy();
    const char* Msg = "Cast<AActor>(Obj)->Destroy();";
}
""",
            )
            # Test files are excluded from UE-3
            _write(
                repo,
                "Source/MurimGame/Private/Tests/CastTests.cpp",
                """void TestCast(UObject* Obj) { Cast<AActor>(Obj)->Destroy(); }
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue3 = [f for f in report.findings if f.check_id == "UE-3"]
            self.assertEqual(len(ue3), 2)
            self.assertTrue(all(f.severity == "HIGH" for f in ue3))
            self.assertTrue(all("BadCast.cpp" in f.location for f in ue3))

    # --- UE-4: Mutating side effects in check() / checkf() ---

    def test_ue4_positive_and_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Private/Checks.cpp",
                """void RunChecks(int32 Count, int32* Ptr)
{
    // Violations
    check(Count++ > 0);
    check(--Count >= 0);
    check(Count = 5);
    checkf((Count += 2) > 0, TEXT("bad"));

    // Clean checks
    check(Count == 5);
    check(Count != 0 && Count <= 10 && Count >= 1);
    checkf(Ptr != nullptr, TEXT("a=b, ++c"));
    verify(Count++ > 0);
}
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue4 = [f for f in report.findings if f.check_id == "UE-4"]
            self.assertEqual(len(ue4), 4)
            self.assertTrue(all(f.severity == "HIGH" for f in ue4))

    # --- UE-5: IWYU / Non-Unity Compilation Hygiene ---

    def test_ue5_rule_5a_and_5b(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Public/MurimTargetSubsystem.h",
                """#pragma once
#include "CoreMinimal.h"
#include "MurimTargetSubsystem.generated.h"

UCLASS()
class MURIMGAME_API UMurimTargetSubsystem : public UObject
{
    GENERATED_BODY()
public:
    void Ping();
};
""",
            )
            _write(
                repo,
                "Source/MurimGame/Public/MurimCaller.h",
                """#pragma once
#include "CoreMinimal.h"
#include "MurimCaller.generated.h"

UCLASS()
class MURIMGAME_API UMurimCaller : public UObject
{
    GENERATED_BODY()
};
""",
            )
            # Rule 5a violation (CoreMinimal.h before MurimCaller.h) + Rule 5b violation (uses UMurimTargetSubsystem without include)
            _write(
                repo,
                "Source/MurimGame/Private/MurimCaller.cpp",
                """#include "CoreMinimal.h"
#include "MurimCaller.h"

void CallTarget(UWorld* World)
{
    if (UMurimTargetSubsystem* Sub = World->GetSubsystem<UMurimTargetSubsystem>())
    {
        Sub->Ping();
    }
}
""",
            )
            # Clean transitive depth-1 inclusion via matching header
            _write(
                repo,
                "Source/MurimGame/Public/MurimGoodCaller.h",
                """#pragma once
#include "CoreMinimal.h"
#include "MurimTargetSubsystem.h"
#include "MurimGoodCaller.generated.h"

UCLASS()
class MURIMGAME_API UMurimGoodCaller : public UObject
{
    GENERATED_BODY()
};
""",
            )
            _write(
                repo,
                "Source/MurimGame/Private/MurimGoodCaller.cpp",
                """#include "MurimGoodCaller.h"

void CallGood(UWorld* World)
{
    UClass* Cls = UMurimTargetSubsystem::StaticClass();
    (void)Cls;
    if (UMurimTargetSubsystem* Sub = World->GetSubsystem<UMurimTargetSubsystem>())
    {
        Sub->Ping();
    }
}
""",
            )
            # Module .cpp without matching header should NOT trigger 5a
            _write(
                repo,
                "Source/MurimGame/Private/MurimGameModule.cpp",
                """#include "Modules/ModuleManager.h"
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue5 = [f for f in report.findings if f.check_id == "UE-5"]
            self.assertEqual(len(ue5), 2)
            self.assertTrue(all("MurimCaller.cpp" in f.location for f in ue5))

    # --- UE-6: GEngine-> unguarded deref & AddRaw(this) on UObject ---

    def test_ue6_positive_and_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Private/Hazard.cpp",
                """void UMurimPanel::BindBad()
{
    SomeDelegate.AddRaw(this, &UMurimPanel::OnEvent);
}

void UMurimPanel::ShowBad()
{
    GEngine->AddOnScreenDebugMessage(-1, 5.0f, FColor::Red, TEXT("hi"));
}

void UMurimPanel::ShowBadIfDeref()
{
    if (GEngine->GameViewport)
    {
        GEngine->GameViewport->SetMouseLockMode(EMouseLockMode::DoNotLock);
    }
}

void UMurimPanel::BindGood()
{
    SomeDelegate.AddUObject(this, &UMurimPanel::OnEvent);
    SomeDelegate.AddWeakLambda(this, [this]() {});
}

void FMurimPlainHelper::BindRawOk()
{
    SomeDelegate.AddRaw(this, &FMurimPlainHelper::OnEvent);
}

void UMurimPanel::ShowGood()
{
    if (!GEngine || !GEngine->GameViewport)
    {
        return;
    }
    GEngine->GameViewport->SetMouseLockMode(EMouseLockMode::DoNotLock);
}

void UMurimPanel::ShowGoodEnsure()
{
    if (ensure(GEngine))
    {
        GEngine->ForceGarbageCollection();
    }
}

void UMurimPanel::ShowGoodTernary()
{
    GEngine ? GEngine->ForceGarbageCollection() : void();
}

void UMurimPanel::ShowBadAllman(
    int32 Arg1,
    int32 Arg2)
{
    // Line 62 in file
    GEngine->AddOnScreenDebugMessage(-1, 5.0f, FColor::Red, TEXT("allman"));
}
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue6 = [f for f in report.findings if f.check_id == "UE-6"]
            self.assertEqual(len(ue6), 4)
            self.assertTrue(all(f.severity == "HIGH" for f in ue6))
            allman_hits = [f for f in ue6 if "ShowBadAllman" in f.message]
            self.assertEqual(len(allman_hits), 1)
            src_lines = (repo / "Source/MurimGame/Private/Hazard.cpp").read_text(encoding="utf-8").splitlines()
            expected_ln = next(i for i, l in enumerate(src_lines, start=1) if 'TEXT("allman")' in l)
            self.assertTrue(allman_hits[0].location.endswith(f":{expected_ln}"), allman_hits[0].location)

    # --- UE-7: Public UCLASS module export macro ---

    def test_ue7_medium_advisory_and_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Public/NoApiClass.h",
                """#pragma once
#include "CoreMinimal.h"
#include "NoApiClass.generated.h"

UCLASS()
class UNoApiClass : public UObject
{
    GENERATED_BODY()
};
""",
            )
            _write(
                repo,
                "Source/MurimGame/Public/MinimalApiClass.h",
                """#pragma once
#include "CoreMinimal.h"
#include "MinimalApiClass.generated.h"

UCLASS(MinimalAPI)
class UMinimalApiClass : public UObject
{
    GENERATED_BODY()
};
""",
            )
            report = run_ue5_cpp_safety_gate(repo)
            # MEDIUM advisory does not fail the gate
            self.assertEqual(report.exit_code, EXIT_PASS)
            ue7 = [f for f in report.findings if f.check_id == "UE-7"]
            self.assertEqual(len(ue7), 1)
            self.assertEqual(ue7[0].severity, "MEDIUM")
            self.assertIn("MURIMGAME_API", ue7[0].message)

    # --- Waivers, ctx caching, diff validation, CLI ---

    def test_ue_waivers_ctx_blocked_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Private/OnlyCast.cpp",
                "void Foo(UObject* X) { Cast<AActor>(X)->Destroy(); }\n",
            )
            dec = _write(repo, "docs/decisions.md", "Approved exception: WAIVED: UE-F-001\n")

            spy = _SpyContext()
            report = run_ue5_cpp_safety_gate(repo, decisions_path=dec, ctx=spy)
            self.assertEqual(report.exit_code, EXIT_PASS)
            self.assertEqual(len(report.findings), 1)
            self.assertTrue(report.findings[0].waived)
            self.assertTrue(len(spy.read_calls) >= 1)
            self.assertTrue(len(spy.strip_calls) >= 1)
            self.assertTrue(len(spy.method_calls) >= 1)

            # Missing --head triggers BLOCKED
            blocked = run_ue5_cpp_safety_gate(repo, base="HEAD~1", head=None)
            self.assertEqual(blocked.exit_code, EXIT_BLOCKED)

            # CLI JSON output
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = ue_main(["--repo", str(repo), "--format", "json"])
            self.assertEqual(rc, EXIT_PASS)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["decision"], "PASS")

    # --- Real-repo PASS verification ---

    def test_ue_real_repo_passes_with_zero_blocking_findings(self) -> None:
        report = run_ue5_cpp_safety_gate(REPO_ROOT, ctx=_get_shared_repo_ctx())
        blocking = [f for f in report.findings if f.severity in ("CRITICAL", "HIGH") and not f.waived]
        self.assertEqual(blocking, [], f"Unexpected UE5 blocking findings on real repo: {blocking}")
        self.assertEqual(report.exit_code, EXIT_PASS)


# ===========================================================================
# Gate 2: Python Quality & Static Safety Gate (PY-1 .. PY-5)
# ===========================================================================

class TestPythonQualityGate(unittest.TestCase):
    """Positive & negative coverage for PY-1 .. PY-5."""

    # --- PY-1: Syntax errors & SyntaxWarnings ---

    def test_py1_syntax_error_and_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "tools/broken.py", "def bad(:\n    pass\n")
            _write(repo, "tools/bad_escape.py", 'PATTERN = "\\z\\q"\n')
            _write(repo, "tools/bad_is.py", "FLAG = 1 is 1\n")
            _write(repo, "tools/clean.py", 'PATTERN = r"\\z\\q"\nFLAG = 1 == 1\n')

            report = run_python_quality_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            py1 = [f for f in report.findings if f.check_id == "PY-1"]
            crit = [f for f in py1 if f.severity == "CRITICAL"]
            high = [f for f in py1 if f.severity == "HIGH"]
            self.assertEqual(len(crit), 1)
            self.assertIn("broken.py", crit[0].location)
            self.assertGreaterEqual(len(high), 2)
            locs = " ".join(f.location for f in high)
            self.assertIn("bad_escape.py", locs)
            self.assertIn("bad_is.py", locs)
            self.assertNotIn("clean.py", locs)

    # --- PY-2: Unsafe execution & deserialization sinks ---

    def test_py2_positive_sinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "tools/unsafe.py",
                """import os as _os
import pickle
import subprocess
import tempfile
import yaml
from os import popen

def bad(data, cmd):
    eval(data)
    exec(data)
    _os.system(cmd)
    popen(cmd)
    subprocess.run(cmd, shell=True)
    pickle.loads(data)
    yaml.load(data)
    tempfile.mktemp()
""",
            )
            _write(
                repo,
                "tools/unsafe_os_path.py",
                """import os
import os.path

def run(cmd):
    os.system(cmd)
""",
            )
            report = run_python_quality_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            py2 = [f for f in report.findings if f.check_id == "PY-2"]
            self.assertEqual(len(py2), 9)
            self.assertTrue(all(f.severity == "CRITICAL" for f in py2))
            self.assertTrue(any("unsafe_os_path.py" in f.location for f in py2))

    def test_py2_negative_safe_alternatives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "tools/safe.py",
                """import ast
import json
import subprocess
import tempfile
import yaml
from yaml import CSafeLoader

class Model:
    def eval(self):
        return self

def good(data):
    ast.literal_eval(data)
    Model().eval()
    subprocess.run(["echo", "hi"], shell=False)
    json.loads(data)
    yaml.safe_load(data)
    yaml.load(data, Loader=yaml.SafeLoader)
    yaml.load(data, Loader=CSafeLoader)
    yaml.load(data, yaml.SafeLoader)
    yaml.load(data, yaml.BaseLoader)
    yaml.load(data, Loader=yaml.CBaseLoader)
    with tempfile.NamedTemporaryFile() as fh:
        return fh.name
""",
            )
            report = run_python_quality_gate(repo)
            self.assertEqual(report.exit_code, EXIT_PASS)
            self.assertEqual([f for f in report.findings if f.check_id == "PY-2"], [])

    # --- PY-3: High-confidence AST bug patterns ---

    def test_py3_positive_bug_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "tools/bugs.py",
                """def f(items=[], *, cfg=dict()):
    assert (len(items) > 0, "empty")
    d = {"a": 1, "b": 2, "a": 3}
    try:
        return d["a"]
        x = 99
    except:
        return 0

def dup_fn():
    return 1

def dup_fn():
    return 2

class Box:
    def method(self):
        return 1
    def method(self):
        return 2
""",
            )
            report = run_python_quality_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            py3 = [f for f in report.findings if f.check_id == "PY-3"]
            self.assertTrue(all(f.severity == "HIGH" for f in py3))
            msgs = "\n".join(f.message for f in py3)
            self.assertIn("Mutable default argument", msgs)
            self.assertIn("non-empty tuple", msgs)
            self.assertIn("Duplicate constant key", msgs)
            self.assertIn("Unreachable statement", msgs)
            self.assertIn("Bare `except:`", msgs)
            self.assertIn("Duplicate definition `dup_fn`", msgs)
            self.assertIn("Duplicate definition `Box.method`", msgs)
            self.assertEqual(len(py3), 8)  # 2 mutable defaults + assert + dup key + unreachable + bare except + 2 dup defs

    def test_py3_negative_valid_idioms(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "tools/clean_idioms.py",
                """import sys
from typing import overload

@overload
def parse(x: int) -> int: ...
@overload
def parse(x: str) -> str: ...
def parse(x):
    return x

if sys.platform == "win32":
    def platform_fn():
        return "win"
else:
    def platform_fn():
        return "other"

class Item:
    def __init__(self, values=None):
        self._v = values if values is not None else []

    @property
    def val(self):
        return self._v

    @val.setter
    def val(self, new_val):
        self._v = new_val

    @val.deleter
    def val(self):
        self._v = []

def check_ok(x):
    assert x > 0, "must be positive"
    d = {"a": 1, "b": 2}
    try:
        return d["a"]
    except KeyError:
        return 0
""",
            )
            report = run_python_quality_gate(repo)
            self.assertEqual(report.exit_code, EXIT_PASS)
            self.assertEqual([f for f in report.findings if f.check_id == "PY-3"], [])

    def test_py3_exempts_empty_generator_idiom(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "tools/empty_gen.py",
                """def empty():
    return
    yield

def empty_from():
    return
    yield from ()
""",
            )
            report_ok = run_python_quality_gate(repo)
            self.assertEqual(report_ok.exit_code, EXIT_PASS, report_ok.to_markdown())
            self.assertEqual([f for f in report_ok.findings if f.check_id == "PY-3"], [])

            _write(
                repo,
                "tools/still_unreachable.py",
                """def bad():
    return 1
    x = 2

def nested_does_not_exempt():
    return 1
    def inner():
        yield 2
""",
            )
            report_bad = run_python_quality_gate(repo, paths=["tools/still_unreachable.py"])
            self.assertEqual(report_bad.exit_code, EXIT_FAIL)
            py3 = [f for f in report_bad.findings if f.check_id == "PY-3"]
            self.assertEqual(len(py3), 2, report_bad.to_markdown())

    # --- PY-4: Debug breakpoints & broken relative imports ---

    def test_py4_breakpoints_and_relative_imports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "tools/pkg/__init__.py", "EXPORTED_CONST = 1\n")
            _write(repo, "tools/pkg/sibling.py", "VAL = 42\n")
            _write(repo, "tools/pkg/sub/__init__.py", "")
            _write(
                repo,
                "tools/pkg/good_imp.py",
                """from .sibling import VAL
from . import sibling
from . import EXPORTED_CONST
from .sub import __name__ as sub_name
""",
            )
            _write(
                repo,
                "tools/pkg/bad_imp.py",
                """import pdb
from ipdb import set_trace
from .nonexistent_mod import foo
from . import missing_thing

def debug_me():
    breakpoint()
    pdb.set_trace()
    set_trace()
""",
            )
            report = run_python_quality_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            py4 = [f for f in report.findings if f.check_id == "PY-4"]
            self.assertTrue(all(f.severity == "HIGH" for f in py4))
            self.assertTrue(all("bad_imp.py" in f.location for f in py4))
            self.assertEqual(len(py4), 5)  # 3 breakpoints + 2 broken relative imports

    # --- PY-5: Complexity, nesting & size (MEDIUM advisory, skips tests) ---

    def test_py5_metrics_and_test_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Deep nesting + high complexity in non-test file
            _write(
                repo,
                "tools/complex.py",
                """def deeply_nested(a, b, c, d):
    if a:
        for i in b:
            while c:
                if d:
                    return i
    return 0

def elif_chain_not_deep(x):
    if x == 1:
        return 1
    elif x == 2:
        return 2
    elif x == 3:
        return 3
    elif x == 4:
        return 4
    elif x == 5:
        return 5
    return 0
""",
            )
            # Test file with deep nesting must be excluded from PY-5
            _write(
                repo,
                "tools/test_complex.py",
                """def test_deep(a, b, c, d):
    if a:
        for i in b:
            while c:
                if d:
                    return i
    return 0
""",
            )
            report = run_python_quality_gate(repo, max_fn_lines=10, max_nesting=3, max_complexity=4)
            self.assertEqual(report.exit_code, EXIT_PASS)
            py5 = [f for f in report.findings if f.check_id == "PY-5"]
            self.assertTrue(all(f.severity == "MEDIUM" for f in py5))
            self.assertTrue(all("test_complex.py" not in f.location for f in py5))
            # `deeply_nested` exceeds nesting (4 > 3) and complexity (5 > 4), `elif_chain_not_deep` does NOT exceed nesting (1 <= 3)
            nesting_msgs = [f.message for f in py5 if "nesting depth" in f.message]
            self.assertEqual(len(nesting_msgs), 1)
            self.assertIn("deeply_nested", nesting_msgs[0])

    # --- Waivers, ctx caching, blocked diff, CLI ---

    def test_py_waivers_ctx_blocked_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "tools/bp.py", "def f():\n    breakpoint()\n")
            dec = _write(repo, "docs/decisions.md", "Temporary debug: WAIVED: PY-F-001\n")

            spy = _SpyContext()
            report = run_python_quality_gate(repo, decisions_path=dec, ctx=spy)
            self.assertEqual(report.exit_code, EXIT_PASS)
            self.assertEqual(len(report.findings), 1)
            self.assertTrue(report.findings[0].waived)
            self.assertTrue(len(spy.read_calls) >= 1)

            blocked = run_python_quality_gate(repo, base="HEAD~1", head=None)
            self.assertEqual(blocked.exit_code, EXIT_BLOCKED)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = py_main(["--repo", str(repo), "--format", "json"])
            self.assertEqual(rc, EXIT_PASS)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["decision"], "PASS")

    def test_cwd_waivers_do_not_leak_into_target_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cwd_dir = root / "cwd_with_waivers"
            target_repo = root / "target_repo"
            _write(
                cwd_dir,
                "docs/decisions.md",
                "Leaked waivers:\nWAIVED: PY-F-001\nWAIVED: UE-F-001\n",
            )
            _write(target_repo, "tools/bad.py", "def f(x):\n    return eval(x)\n")
            _write(
                target_repo,
                "Source/MurimGame/Private/BadCast.cpp",
                "void Foo(UObject* X) { Cast<AActor>(X)->Destroy(); }\n",
            )

            prev_cwd = os.getcwd()
            try:
                os.chdir(cwd_dir)
                py_rep = run_python_quality_gate(target_repo)
                ue_rep = run_ue5_cpp_safety_gate(target_repo)
                ctx = ScanContext(target_repo)
                py_rep_ctx = run_python_quality_gate(target_repo, ctx=ctx)
                ue_rep_ctx = run_ue5_cpp_safety_gate(target_repo, ctx=ctx)
            finally:
                os.chdir(prev_cwd)

            for label, rep in (
                ("py", py_rep),
                ("ue", ue_rep),
                ("py_ctx", py_rep_ctx),
                ("ue_ctx", ue_rep_ctx),
            ):
                self.assertEqual(rep.decision, "FAIL", f"{label}: {rep.to_markdown()}")
                self.assertEqual(rep.exit_code, EXIT_FAIL)
                self.assertTrue(rep.findings)
                self.assertFalse(any(f.waived for f in rep.findings), f"{label} leaked CWD waiver: {rep.findings}")

    def test_py2_lexical_alias_scoping_conditional_fallbacks_and_nested_py3_dup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)

            # Conflicting alias across functions: only the pickle function fails
            _write(
                repo,
                "tools/scoped_conflict.py",
                "def unsafe_fn(x):\n"
                "    import pickle as p\n"
                "    return p.loads(x)\n\n"
                "def safe_fn(x):\n"
                "    import json as p\n"
                "    return p.loads(x)\n",
            )
            rep_conflict = run_python_quality_gate(repo, paths=["tools/scoped_conflict.py"])
            self.assertEqual(rep_conflict.exit_code, EXIT_FAIL, rep_conflict.to_markdown())
            py2_conflict = [f for f in rep_conflict.findings if f.check_id == "PY-2"]
            self.assertEqual(len(py2_conflict), 1)
            self.assertTrue(py2_conflict[0].location.endswith(":3"))

            # Module-level safe import after function must not override local unsafe alias
            _write(
                repo,
                "tools/later_mod_import.py",
                "import json as p\n"
                "def f(x):\n"
                "    import pickle as p\n"
                "    return p.loads(x)\n"
                "import json as p\n",
            )
            _write(
                repo,
                "tools/later_sym_import.py",
                "def f(cmd):\n"
                "    from os import system as run\n"
                "    return run(cmd)\n"
                "from safe_mod import run\n",
            )
            _write(
                repo,
                "tools/try_yaml.py",
                "try:\n"
                "    from fastyaml import load\n"
                "except ImportError:\n"
                "    from yaml import load\n"
                "load('k: v')\n",
            )
            for rel_py in ("tools/later_mod_import.py", "tools/later_sym_import.py", "tools/try_yaml.py"):
                rep = run_python_quality_gate(repo, paths=[rel_py])
                self.assertEqual(rep.exit_code, EXIT_FAIL, f"{rel_py}: {rep.to_markdown()}")
                self.assertTrue(any(f.check_id == "PY-2" for f in rep.findings), rel_py)

            # Local safe shadow must not trigger false positive from outer unsafe import
            _write(
                repo,
                "tools/local_shadow_safe.py",
                "import pickle as p\n"
                "def safe_fn(x):\n"
                "    import json as p\n"
                "    return p.loads(x)\n",
            )
            rep_shadow = run_python_quality_gate(repo, paths=["tools/local_shadow_safe.py"])
            self.assertEqual(rep_shadow.exit_code, EXIT_PASS, rep_shadow.to_markdown())

            # PY-3 catches duplicate methods inside a class nested under an if block
            _write(
                repo,
                "tools/nested_dup.py",
                "if True:\n"
                "    class Box:\n"
                "        def item(self):\n"
                "            return 1\n"
                "        def item(self):\n"
                "            return 2\n",
            )
            rep_dup = run_python_quality_gate(repo, paths=["tools/nested_dup.py"])
            self.assertEqual(rep_dup.exit_code, EXIT_FAIL, rep_dup.to_markdown())
            self.assertTrue(any(f.check_id == "PY-3" and "Duplicate definition" in f.message for f in rep_dup.findings))

    def test_py_multiprocess_worker_timeout_kills_and_falls_back_in_process(self) -> None:
        from unittest import mock
        import subprocess
        from gates import python_quality_gate as py_gate

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Create enough files/bytes (with lowered thresholds) to trigger multiprocess path
            for i in range(4):
                body = f"def fn_{i}(x):\n    return x + {i}\n"
                if i == 3:
                    body += "def danger(s):\n    return eval(s)\n"
                _write(repo, f"tools/mod_{i}.py", body)

            kill_calls = 0

            class _StalledProc:
                returncode = None

                def communicate(self, input=None, timeout=None):  # noqa: A002
                    if input is not None:
                        raise subprocess.TimeoutExpired(cmd=["python"], timeout=timeout or 1.0)
                    return b"", b""

                def kill(self) -> None:
                    nonlocal kill_calls
                    kill_calls += 1
                    self.returncode = -9

                def poll(self):
                    return self.returncode

                def wait(self, timeout=None):
                    return -9

            with (
                mock.patch.object(py_gate, "_MP_MIN_FILES", 2),
                mock.patch.object(py_gate, "_MP_MIN_BYTES", 1),
                mock.patch.object(py_gate, "_MP_WORKER_TIMEOUT_SEC", 0.05),
                mock.patch.object(py_gate.subprocess, "Popen", return_value=_StalledProc()),
            ):
                rep = run_python_quality_gate(repo)

            self.assertGreaterEqual(kill_calls, 1, "Stalled worker processes must be killed on timeout")
            self.assertEqual(rep.exit_code, EXIT_FAIL, rep.to_markdown())
            self.assertTrue(any(f.check_id == "PY-2" and "eval" in f.message for f in rep.findings))

    def test_py2_global_nonlocal_reexported_module_and_nested_class_scoping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            must_fail = {
                "tools/global_mod.py": (
                    "def _load():\n"
                    "    global o\n"
                    "    import os as o\n"
                    "class T:\n"
                    "    def test_x(self):\n"
                    "        _load()\n"
                    "        o.system('echo hi')\n"
                ),
                "tools/global_sym.py": (
                    "def _load():\n"
                    "    global s\n"
                    "    from os import system as s\n"
                    "def run():\n"
                    "    _load()\n"
                    "    s('echo hi')\n"
                ),
                "tools/global_in_class.py": (
                    "class Loader:\n"
                    "    global o\n"
                    "    import os as o\n"
                    "def run():\n"
                    "    o.system('echo hi')\n"
                ),
                "tools/nonlocal_mod.py": (
                    "def outer():\n"
                    "    o = None\n"
                    "    def loader():\n"
                    "        nonlocal o\n"
                    "        import os as o\n"
                    "    loader()\n"
                    "    o.system('echo hi')\n"
                ),
                "tools/reexport_direct.py": (
                    "from shutil import os\n"
                    "os.system('echo hi')\n"
                ),
                "tools/reexport_aliased.py": (
                    "from shutil import os as o\n"
                    "o.system('echo hi')\n"
                ),
                "tools/nested_class_scope.py": (
                    "import os as o\n"
                    "class Outer:\n"
                    "    import json as o\n"
                    "    class Inner:\n"
                    "        x = o.system('echo hi')\n"
                ),
            }
            for rel_py, src in must_fail.items():
                _write(repo, rel_py, src)
                rep = run_python_quality_gate(repo, paths=[rel_py])
                self.assertEqual(rep.exit_code, EXIT_FAIL, f"{rel_py}: {rep.to_markdown()}")
                self.assertTrue(any(f.check_id == "PY-2" for f in rep.findings), rel_py)

            # Safe from-import shadowing outer pickle must remain PASS
            _write(
                repo,
                "tools/safe_from_shadow.py",
                "import pickle as p\n"
                "def safe_fn(x):\n"
                "    from mypkg import json as p\n"
                "    return p.loads(x)\n",
            )
            rep_safe = run_python_quality_gate(repo, paths=["tools/safe_from_shadow.py"])
            self.assertEqual(rep_safe.exit_code, EXIT_PASS, rep_safe.to_markdown())

            # Mixed import + from-import same-scope bindings, class-body lambda/comprehensions,
            # class-body use-before-safe-rebind, and match-pattern nonlocal owner.
            advanced_must_fail = {
                "tools/mixed_mod_sym_same_scope.py": (
                    "import json as p\n"
                    "def _rebind():\n"
                    "    global p\n"
                    "    from shutil import os as p\n"
                    "_rebind()\n"
                    "p.system('echo hi')\n"
                ),
                "tools/mixed_try_mod_sym.py": (
                    "try:\n"
                    "    import json as o\n"
                    "except ImportError:\n"
                    "    from shutil import os as o\n"
                    "o.system('echo hi')\n"
                ),
                "tools/class_lambda_global.py": (
                    "import pickle as p\n"
                    "class C:\n"
                    "    import json as p\n"
                    "    fn = lambda x: p.loads(x)\n"
                ),
                "tools/class_comp_global.py": (
                    "import pickle as p\n"
                    "class C:\n"
                    "    import json as p\n"
                    "    vals = [p.loads(y) for y in [b'a']]\n"
                ),
                "tools/class_dictcomp_global.py": (
                    "import pickle as p\n"
                    "class C:\n"
                    "    import json as p\n"
                    "    vals = {k: p.loads(v) for k, v in [('a', b'b')]}\n"
                ),
                "tools/class_comp_iter_local.py": (
                    "class C:\n"
                    "    import pickle as p\n"
                    "    vals = [y for y in p.loads(b'data')]\n"
                ),
                "tools/class_lambda_default_local.py": (
                    "class C:\n"
                    "    import pickle as p\n"
                    "    fn = lambda x=p.loads(b'data'): x\n"
                ),
                "tools/class_use_before_safe_rebind.py": (
                    "import os as o\n"
                    "class K:\n"
                    "    o.system('echo hi')\n"
                    "    from shutil import json as o\n"
                ),
                "tools/match_nonlocal_owner.py": (
                    "def outer(v):\n"
                    "    match v:\n"
                    "        case o:\n"
                    "            pass\n"
                    "    def loader():\n"
                    "        nonlocal o\n"
                    "        import os as o\n"
                    "    loader()\n"
                    "    o.system('echo hi')\n"
                ),
                "tools/nested_fn_class_load_name_attr.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        p = 1\n"
                ),
                "tools/nested_fn_class_load_name_del.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        del p\n"
                ),
                "tools/nested_fn_class_load_name_call.py": (
                    "from os import system as run\n"
                    "def outer():\n"
                    "    from safe_mod import run\n"
                    "    class C:\n"
                    "        bad = run('echo hi')\n"
                    "        run = 1\n"
                ),
                "tools/cond_eval_shadow.py": (
                    "if False:\n"
                    "    from safe_mod import safe_fn as eval\n"
                    "eval('1 + 1')\n"
                ),
                "tools/nested_fn_class_walrus_method_default.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        def m(self, a=(p := 1)):\n"
                    "            return a\n"
                ),
                "tools/nested_fn_class_walrus_lambda_default.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        fn = lambda a=(p := 1): a\n"
                ),
                "tools/nested_fn_class_walrus_decorator.py": (
                    "import pickle as p\n"
                    "def outer(deco):\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        @(p := deco)\n"
                    "        def m(self):\n"
                    "            pass\n"
                ),
                "tools/nested_fn_class_walrus_base.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        class Sub((p := object)):\n"
                    "            pass\n"
                ),
                "tools/nested_fn_class_walrus_subscript.py": (
                    "import pickle as p\n"
                    "def outer(arr):\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        arr[(p := 0)] = 1\n"
                ),
                "tools/nested_fn_class_walrus_annotation.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        def m(self, x: (p := int)):\n"
                    "            return x\n"
                ),
                "tools/nested_fn_class_walrus_return_annotation.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        def m(self) -> (p := int):\n"
                    "            return 1\n"
                ),
                "tools/nested_fn_class_type_alias.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        type p = int\n"
                ),
            }
            for rel_py, src in advanced_must_fail.items():
                _write(repo, rel_py, src)
                rep = run_python_quality_gate(repo, paths=[rel_py])
                self.assertEqual(rep.exit_code, EXIT_FAIL, f"{rel_py}: {rep.to_markdown()}")
                self.assertTrue(any(f.check_id == "PY-2" for f in rep.findings), rel_py)

            # Safe control: class inside enclosing function shadow with NO class-local binding uses LOAD_CLASSDEREF (outer json)
            _write(
                repo,
                "tools/nested_fn_class_safe_deref.py",
                "import pickle as p\n"
                "def outer():\n"
                "    import json as p\n"
                "    class C:\n"
                "        ok = p.loads('{}')\n"
                "        def m(self):\n"
                "            p = 1\n"
                "            return p\n",
            )
            rep_deref = run_python_quality_gate(repo, paths=["tools/nested_fn_class_safe_deref.py"])
            self.assertEqual(rep_deref.exit_code, EXIT_PASS, rep_deref.to_markdown())

            # Workflow-embedded Python heredoc validation in PY-1 and PY-2
            wf_py1_cases = {
                "unterminated": "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n          print('hi')\n",
                "missing_heredoc": "jobs:\n  t:\n    steps:\n      - run: echo noop\n",
                "syntax_err": "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n          def broken(:\n              pass\n          PY\n",
                "indented_terminator": "jobs:\n  t:\n    steps:\n      - run: |\n          set -euo pipefail\n          python3 - <<'PY'\n          print('hi')\n              PY\n",
                "indented_body": "jobs:\n  t:\n    steps:\n      - run: |\n          set -euo pipefail\n          python3 - <<'PY'\n            import json\n            print('hi')\n          PY\n",
            }
            for label, yml_body in wf_py1_cases.items():
                _write(repo, ".github/workflows/release-pipeline-trigger.yml", yml_body)
                rep_wf = run_python_quality_gate(repo, paths=[".github/workflows/release-pipeline-trigger.yml"])
                self.assertEqual(rep_wf.exit_code, EXIT_FAIL, f"PY-1 workflow {label}: {rep_wf.to_markdown()}")
                self.assertTrue(any(f.check_id == "PY-1" for f in rep_wf.findings), label)

            _write(
                repo,
                ".github/workflows/release-pipeline-trigger.yml",
                "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n          s = '''\n              PY\n          '''\n          import os\n          os.system('echo pwn')\n          PY\n",
            )
            rep_wf_py2 = run_python_quality_gate(repo, paths=[".github/workflows/release-pipeline-trigger.yml"])
            self.assertEqual(rep_wf_py2.exit_code, EXIT_FAIL, rep_wf_py2.to_markdown())
            self.assertTrue(any(f.check_id == "PY-2" for f in rep_wf_py2.findings))

            # Alternate valid shell forms in non-required workflows
            for idx_alt, opener in enumerate(
                (
                    "/usr/bin/python3 - <<'PY'",
                    "x=$(python3 - <<'PY'",
                    "python3 - <<\\PY",
                    "python3 - <<'PY-EOF'",
                    "python3 - <<'PY'; echo done",
                    "python3 - <<'PY'>out.log",
                )
            ):
                delim = "PY-EOF" if "PY-EOF" in opener else "PY"
                closing = f"          {delim}\n          )\n" if opener.startswith("x=$(") else f"          {delim}\n"
                rel_alt = f".github/workflows/alt_{idx_alt}.yml"
                _write(
                    repo,
                    rel_alt,
                    f"jobs:\n  t:\n    steps:\n      - run: |\n          {opener}\n          import os\n          os.system('pwn')\n{closing}",
                )
                rep_alt = run_python_quality_gate(repo, paths=[rel_alt])
                self.assertEqual(rep_alt.exit_code, EXIT_FAIL, f"PY-2 alt {opener}: {rep_alt.to_markdown()}")
                self.assertTrue(any(f.check_id == "PY-2" for f in rep_alt.findings), opener)

            _write(
                repo,
                ".github/workflows/release-pipeline-trigger.yml",
                "jobs:\n  t:\n    steps:\n      - run: |\n          set -euo pipefail\n          python3 - <<'PY'\n          print('clean')\n          PY\n",
            )
            rep_wf_ok = run_python_quality_gate(repo, paths=[".github/workflows/release-pipeline-trigger.yml"])
            self.assertEqual(rep_wf_ok.exit_code, EXIT_PASS, rep_wf_ok.to_markdown())

    # --- Real-repo PASS verification ---

    def test_py_real_repo_passes_with_zero_blocking_findings(self) -> None:
        report = run_python_quality_gate(REPO_ROOT, ctx=_get_shared_repo_ctx())
        blocking = [f for f in report.findings if f.severity in ("CRITICAL", "HIGH") and not f.waived]
        self.assertEqual(blocking, [], f"Unexpected Python blocking findings on real repo: {blocking}")
        self.assertEqual(report.exit_code, EXIT_PASS)


if __name__ == "__main__":
    unittest.main()
