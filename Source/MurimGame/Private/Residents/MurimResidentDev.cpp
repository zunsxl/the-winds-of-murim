#include "Residents/MurimResidentDev.h"

#if !UE_BUILD_SHIPPING

#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Hero/MurimHeroCharacter.h"
#include "RenderingThread.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentLook.h"
#include "Residents/MurimResidentMaterial.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Residents/MurimResidentSubsystem.h"
#include "SkeletalRenderPublic.h"

namespace
{
void RequestResidentWalk(const TArray<FString>& Args, UWorld* World)
{
	int32 Id = 0;
	const auto* People = World ? World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	auto* Navigation = World ? World->GetSubsystem<UMurimResidentNavigationSubsystem>() : nullptr;
	if (People && Navigation && Args.Num() == 2 && LexTryParseString(Id, *Args[0]))
	{
		if (AMurimResidentActor* Person = People->FindResident(Id))
		{
			if (Args[1] == TEXT("stop"))
			{
				Navigation->Stop(Person);
				return;
			}
			if (Navigation->WalkToPlace(Person, Args[1]))
			{
				return;
			}
		}
	}
	UE_LOG(LogMurimGame, Warning, TEXT("Walk refused. In a live city use murim.Residents.Walk <id> <place or stop>"));
}

const FAutoConsoleCommandWithWorldAndArgs
    ResidentWalkCommand(TEXT("murim.Residents.Walk"),
                        TEXT("Walk to a surveyed destination. Example: murim.Residents.Walk 1 D4-02_Training"),
                        FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&RequestResidentWalk), ECVF_Cheat);

// A wardrobe preview swaps colour, silhouette and scale instantly. Reprojecting the
// last frame can leave the previous person's load floating against their replacement.
void CutLookPreview(UWorld* World)
{
	if (APlayerController* Viewer = World->GetFirstPlayerController(); Viewer && Viewer->PlayerCameraManager)
	{
		Viewer->PlayerCameraManager->SetGameCameraCutThisFrame();
	}
}

void PreviewResidentLook(const TArray<FString>& Args, UWorld* World)
{
	auto* People = World ? World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	if (People && Args.Num() == 1)
	{
		if (Args[0] == TEXT("reset"))
		{
			People->ResetLooks();
			CutLookPreview(World);
			return;
		}
		int32 Id = 0;
		if (Args[0].IsNumeric() && LexTryParseString(Id, *Args[0]) && FString::FromInt(Id) == Args[0] &&
		    MurimResidentDev::SetLook(World, Id) != INDEX_NONE)
		{
			return;
		}
	}
	UE_LOG(LogMurimGame, Warning, TEXT("Look refused. In a live city use murim.Residents.Look <1..310 or reset>"));
}

const FAutoConsoleCommandWithWorldAndArgs
    ResidentLookCommand(TEXT("murim.Residents.Look"),
                        TEXT("Preview one look on its standing model. Use reset to restore all 24."),
                        FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&PreviewResidentLook), ECVF_Cheat);

constexpr float MostHeldYawDeg = 90.0f;
constexpr float MostHeldPitchDeg = 60.0f;

TAutoConsoleVariable<int32> CVarResidentHold(TEXT("murim.Residents.Hold"), 0,
                                             TEXT("1 freezes lids and eyes of every resident at the values below."));
TAutoConsoleVariable<float> CVarResidentBlink(TEXT("murim.Residents.Blink"), 0.0f,
                                              TEXT("Lids while held. 0 is open, 1 is shut."));
TAutoConsoleVariable<float> CVarResidentLookYaw(TEXT("murim.Residents.LookYaw"), 0.0f,
                                                TEXT("Look while held, in degrees from the body to its own right."));
TAutoConsoleVariable<float> CVarResidentLookPitch(TEXT("murim.Residents.LookPitch"), 0.0f,
                                                  TEXT("Look while held, in degrees up."));
TAutoConsoleVariable<int32> CVarResidentForceLod(TEXT("murim.Residents.ForceLod"), -1,
                                                 TEXT("Detail level of every resident, 0 to 2. -1 goes by distance."));
TAutoConsoleVariable<int32> CVarResidentSurfaceHelp(
    TEXT("murim.Residents.SurfaceHelp"), 1,
    TEXT("0 shows moves without what the surfaces do against clothes coming through each other. Counts from the next move."));

/** The console can refuse a value without a word to the caller, so whoever writes has to read it back. */
template <typename TValue> void Write(TAutoConsoleVariable<TValue>& Variable, TValue Value)
{
	const uint32 Now = static_cast<uint32>(Variable->GetFlags()) & static_cast<uint32>(ECVF_SetByMask);
	const uint32 By =
	    FMath::Max(Now, static_cast<uint32>(ECVF_SetByCode)); // Typed into the console, it stays that high
	Variable->Set(Value, static_cast<EConsoleVariableFlags>(By));
}

/** NaN fails every comparison and becomes 0. */
float InRange(float Value, float Least, float Most)
{
	return Value >= Least && Value <= Most ? Value : (Value > Most ? Most : (Value < Least ? Least : 0.0f));
}
} // namespace

MurimResidentDev::FFace MurimResidentDev::GetFace()
{
	FFace Face;
	Face.bHold = CVarResidentHold.GetValueOnGameThread() != 0;
	Face.Blink = InRange(CVarResidentBlink.GetValueOnGameThread(), 0.0f, 1.0f);
	Face.LookYawDeg = InRange(CVarResidentLookYaw.GetValueOnGameThread(), -MostHeldYawDeg, MostHeldYawDeg);
	Face.LookPitchDeg = InRange(CVarResidentLookPitch.GetValueOnGameThread(), -MostHeldPitchDeg, MostHeldPitchDeg);
	return Face;
}

int32 MurimResidentDev::GetForcedLod()
{
	return FMath::Clamp(CVarResidentForceLod.GetValueOnGameThread(), -1, 2);
}

bool MurimResidentDev::HasSurfaceHelp()
{
	return CVarResidentSurfaceHelp.GetValueOnGameThread() != 0;
}

bool MurimResidentDev::SetFace(const FFace& Face)
{
	const float Blink = InRange(static_cast<float>(Face.Blink), 0.0f, 1.0f);
	const float Yaw = InRange(static_cast<float>(Face.LookYawDeg), -MostHeldYawDeg, MostHeldYawDeg);
	const float Pitch = InRange(static_cast<float>(Face.LookPitchDeg), -MostHeldPitchDeg, MostHeldPitchDeg);
	Write(CVarResidentHold, Face.bHold ? 1 : 0);
	Write(CVarResidentBlink, Blink);
	Write(CVarResidentLookYaw, Yaw);
	Write(CVarResidentLookPitch, Pitch);
	const FFace Now = GetFace();
	return Now.bHold == Face.bHold && FMath::IsNearlyEqual(Now.Blink, Blink, 1e-4) &&
	       FMath::IsNearlyEqual(Now.LookYawDeg, Yaw, 1e-3) && FMath::IsNearlyEqual(Now.LookPitchDeg, Pitch, 1e-3);
}

bool MurimResidentDev::SetForcedLod(int32 Lod)
{
	const int32 Wanted = FMath::Clamp(Lod, -1, 2);
	Write(CVarResidentForceLod, Wanted);
	return GetForcedLod() == Wanted;
}

int32 MurimResidentDev::SetLook(UWorld* World, int32 LookId)
{
	auto* People = World ? World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	if (People && LookId >= 1 && LookId <= FMurimResidentLooks::Count && People->ApplyLook(LookId))
	{
		CutLookPreview(World);
		for (const AMurimResidentActor* Person : People->GetResidents())
		{
			if (IsValid(Person) && Person->GetLookId() == LookId)
			{
				return Person->GetResident().Id;
			}
		}
	}
	return INDEX_NONE;
}

void MurimResidentDev::Reset()
{
	SetFace(FFace{});
	SetForcedLod(-1);
	Write(CVarResidentSurfaceHelp, 1);
}

bool MurimResidentDev::HasWholeCast(UWorld* World, FString& OutAbsent)
{
	UMurimResidentSubsystem* Residents = World ? World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	if (!Residents)
	{
		OutAbsent = TEXT("no residents in this world");
		return false;
	}
	Residents->FinishCast();
	OutAbsent = Residents->DescribeAbsent();
	return OutAbsent.IsEmpty();
}

namespace
{
/** The rendered level can lag the prediction. Read it after the screenshot, before another game tick. */
int32 RenderedResidentLod(const USkeletalMeshComponent& Mesh)
{
	const FSkeletalMeshObject* Object = Mesh.GetMeshObject();
	int32 Lod = INDEX_NONE;
	if (Object && Mesh.WasRecentlyRendered())
	{
		ENQUEUE_RENDER_COMMAND(MurimReadResidentLod)
		(
		    [Object, &Lod](FRHICommandListImmediate&)
		    {
			    // With no dynamic data GetLOD() would report 0 even when there was nothing to draw.
			    Lod = Object->HaveValidDynamicData() ? Object->GetLOD() : INDEX_NONE;
		    });
		FlushRenderingCommands();
	}
	return Lod;
}

/** Check the finished pose against both lids and both eyes on the mesh. The proxy keeps one shape at 0.0001. */
bool ResidentShapesMatch(const USkeletalMeshComponent& Mesh, const FMurimResidentFace& Face)
{
	const IConsoleVariable* Morphs = IConsoleManager::Get().FindConsoleVariable(TEXT("r.MorphTarget.Enable"));
	if (Mesh.bDisableMorphTarget || Mesh.ActiveMorphTargets.IsEmpty() || (Morphs && !Morphs->GetInt()))
	{
		return false;
	}
	const auto Eye = [&](const TCHAR* Side, const FMurimResidentLookWeights& Look)
	{
		const auto Matches = [&](const TCHAR* Name, double Weight)
		{
			const FName Shape(*(FString(Name) + Side));
			return FMath::IsNearlyEqual(Mesh.GetMorphTarget(Shape), static_cast<float>(Weight), 0.0002f);
		};
		return Matches(TEXT("eyeBlink"), MurimResidentEyes::LidWeight(Face.Blink)) &&
		       Matches(TEXT("eyeLookIn"), Look.In) && Matches(TEXT("eyeLookOut"), Look.Out) &&
		       Matches(TEXT("eyeLookUp"), Look.Up) && Matches(TEXT("eyeLookDown"), Look.Down);
	};
	return Eye(TEXT("Left"), Face.LeftLook) && Eye(TEXT("Right"), Face.RightLook);
}
} // namespace

TSharedPtr<FJsonObject> MurimResidentDev::CaptureState(const UWorld* World, int32 Id)
{
	const auto* Cast = World ? World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	const AMurimResidentActor* Person = Cast ? Cast->FindResident(Id) : nullptr;
	const UMurimResidentAnimInstance* Anim = Person ? Person->GetAnim() : nullptr;
	if (!Anim || !Anim->GetFace().bPosed)
	{
		return nullptr;
	}
	const USkeletalMeshComponent& Mesh = *Person->GetMesh();
	const int32 Lod = RenderedResidentLod(Mesh);
	const FMurimResidentFace& Face = Anim->GetFace();
	// The mesh faces +Y. Report the evaluated target and the head relative to the body, including the stance.
	const auto BodyAngles = [](const FVector& V) { return FVector(V.Y, -V.X, V.Z).Rotation(); };
	const FRotator Look = BodyAngles(Face.PlaceCm - Face.StanceMiddleCm);
	const FRotator Head = BodyAngles(Face.HeadTurn.RotateVector(FVector::YAxisVector));
	const TSharedRef<FJsonObject> State = MakeShared<FJsonObject>();
	State->SetNumberField(TEXT("id"), Person->GetResident().Id);
	State->SetNumberField(TEXT("forcedLod"), Mesh.GetForcedLOD() - 1);
	State->SetNumberField(TEXT("lod"), Lod);
	const TArray<float>& Slots = Mesh.GetCustomPrimitiveData().Data;
	constexpr int32 Garment = MurimResidentMaterial::GarmentSlot;
	State->SetNumberField(TEXT("garmentLod"), Slots.IsValidIndex(Garment) ? Slots[Garment] : 0.0f);
	// Read the mesh again at the frame, even for the original looks. Unallocated primitive data reads as zero.
	State->SetNumberField(TEXT("lookId"), Person->GetLookId());
	State->SetNumberField(TEXT("heightScale"), Mesh.GetComponentTransform().GetScale3D().Z);
	TArray<TSharedPtr<FJsonValue>> LookSlots;
	constexpr int32 First = MurimResidentMaterial::LookSlot;
	for (int32 Slot = First; Slot < First + MurimResidentMaterial::LookCount; ++Slot)
	{
		LookSlots.Add(MakeShared<FJsonValueNumber>(Slots.IsValidIndex(Slot) ? Slots[Slot] : 0.0f));
	}
	State->SetArrayField(TEXT("lookSlots"), LookSlots);
	State->SetBoolField(TEXT("held"), GetFace().bHold);
	State->SetBoolField(TEXT("shapesMatch"), Lod >= 0 && Lod < 2 && ResidentShapesMatch(Mesh, Face));
	State->SetNumberField(TEXT("blink"), Face.Blink);
	State->SetNumberField(TEXT("lookYawDeg"), Look.Yaw);
	State->SetNumberField(TEXT("lookPitchDeg"), Look.Pitch);
	State->SetNumberField(TEXT("headYawDeg"), Head.Yaw);
	State->SetNumberField(TEXT("headPitchDeg"), Head.Pitch);
	State->SetBoolField(TEXT("askedToLook"), Anim->IsAskedToLook());
	State->SetBoolField(TEXT("followsTarget"), Anim->GetGaze().bFollowsTarget);
	State->SetNumberField(TEXT("worldSeconds"), World->GetTimeSeconds());
	const auto Position = [&State](const TCHAR* Name, const FVector& V)
	{
		State->SetArrayField(Name, {MakeShared<FJsonValueNumber>(V.X), MakeShared<FJsonValueNumber>(V.Y),
		                            MakeShared<FJsonValueNumber>(V.Z)});
	};
	Position(TEXT("eyesCm"), Person->GetEyesCm());
	Position(TEXT("placeCm"), Mesh.GetComponentTransform().TransformPosition(Face.PlaceCm));
	const AMurimGameMode* Mode = World->GetAuthGameMode<AMurimGameMode>();
	if (Mode && Mode->IsHeroActive() && Mode->GetHero())
	{
		Position(TEXT("heroEyesCm"), UMurimResidentSubsystem::HeroEyesCm(*Mode->GetHero()));
	}
	return State;
}

FString MurimResidentDev::DescribeNearest(const UWorld* World)
{
	const UMurimResidentSubsystem* Residents = World ? World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	const AMurimGameMode* Mode = World ? World->GetAuthGameMode<AMurimGameMode>() : nullptr;
	FMurimViewPose View;
	if (!Residents || !Mode || !Mode->GetViewPose(View))
	{
		return TEXT("no view");
	}
	const AMurimResidentActor* Nearest = nullptr;
	double NearestCm = 0.0;
	for (const AMurimResidentActor* Person : Residents->GetResidents())
	{
		const double Cm =
		    IsValid(Person) ? FVector::Dist(Person->GetMesh()->Bounds.Origin, View.LensCm) : UE_BIG_NUMBER;
		if (IsValid(Person) && (!Nearest || Cm < NearestCm))
		{
			Nearest = Person;
			NearestCm = Cm;
		}
	}
	return Nearest ? FString::Printf(TEXT("%s at %.0f cm uses LOD%d"),
	                                 *FMurimResidentsConfig::NameOf(Nearest->GetResident().Id), NearestCm,
	                                 Nearest->GetMesh()->GetPredictedLODLevel())
	               : FString(TEXT("nobody"));
}

#endif
