#include "Residents/MurimResidentDev.h"

#if !UE_BUILD_SHIPPING

#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimGameMode.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentSubsystem.h"

namespace
{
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

/** The console can refuse a value without a word to the caller, so whoever writes has to read it back. */
template <typename TValue>
void Write(TAutoConsoleVariable<TValue>& Variable, TValue Value)
{
	const uint32 Now = static_cast<uint32>(Variable->GetFlags()) & static_cast<uint32>(ECVF_SetByMask);
	const uint32 By = FMath::Max(Now, static_cast<uint32>(ECVF_SetByCode)); // Typed into the console, it stays that high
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

void MurimResidentDev::Reset()
{
	SetFace(FFace{});
	SetForcedLod(-1);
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
		const double Cm = IsValid(Person) ? FVector::Dist(Person->GetMesh()->Bounds.Origin, View.LensCm) : UE_BIG_NUMBER;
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
