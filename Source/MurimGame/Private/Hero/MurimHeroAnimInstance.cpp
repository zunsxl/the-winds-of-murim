#include "Hero/MurimHeroAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Hero/MurimHeroAnimProxy.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "Misc/PackageName.h"

namespace
{
const TCHAR* const GClipFolder = TEXT("/Game/Characters/HuaYan/Animations/");
constexpr double GWindPullCmPerSec2 = 130.0; // At full wind strength
constexpr double GShelteredWind = 0.12;
} // namespace

FAnimInstanceProxy* UMurimHeroAnimInstance::CreateAnimInstanceProxy()
{
	return new FMurimHeroAnimProxy(this);
}

void UMurimHeroAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void UMurimHeroAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	bSnapPending = true;
	USkeletalMeshComponent* Component = GetSkelMeshComponent();
	USkeletalMesh* Mesh = Component ? Component->GetSkeletalMeshAsset() : nullptr;
	if (!Mesh || Mesh == PreparedMesh)
	{
		return;
	}
	// She is always in view, and her feet and hair need every frame.
	Component->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Component->bEnableUpdateRateOptimizations = false;
	PreparedMesh = Mesh;
	LoadClips();
}

void UMurimHeroAnimInstance::CollectPreloadClipPaths(TArray<FSoftObjectPath>& OutPaths)
{
	FMurimHeroClipSet TempSet;
	if (!TempSet.LoadFacts())
	{
		return;
	}
	for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
	{
		const FMurimHeroClipFact& Fact = TempSet.Facts[Index];
		if (!Fact.bListed)
		{
			continue;
		}
		const FString Package = GClipFolder + Fact.Asset;
		if (FPackageName::DoesPackageExist(Package))
		{
			OutPaths.AddUnique(FSoftObjectPath(Package + TEXT(".") + Fact.Asset));
		}
	}
}

void UMurimHeroAnimInstance::LoadClips()
{
	FMurimHeroAnimProxy& Proxy = GetProxyOnGameThread<FMurimHeroAnimProxy>();
	const bool bHasFacts = Proxy.Core.Clips.LoadFacts();
	Clips.Reset();
	Clips.SetNum(GMurimHeroClipCount);
	FString Missing;
	for (int32 Index = 0; bHasFacts && Index < GMurimHeroClipCount; ++Index)
	{
		const FMurimHeroClipFact& Fact = Proxy.Core.Clips.Facts[Index];
		if (Fact.bListed)
		{
			const FString Package = GClipFolder + Fact.Asset;
			const FString ObjectPath = Package + TEXT(".") + Fact.Asset;
			UAnimSequence* LoadedClip = FindObject<UAnimSequence>(nullptr, *ObjectPath);
			if (!LoadedClip && FPackageName::DoesPackageExist(Package))
			{
				LoadedClip = TSoftObjectPtr<UAnimSequence>(FSoftObjectPath(ObjectPath)).LoadSynchronous();
			}
			Clips[Index] = LoadedClip;
		}
		if (Clips[Index] && Clips[Index]->GetSkeleton() != PreparedMesh->GetSkeleton())
		{
			Clips[Index] = nullptr;
		}
		if (!Clips[Index])
		{
			Missing += (Missing.IsEmpty() ? TEXT("") : TEXT(", "));
			Missing += FMurimHeroClipSet::NameOf(static_cast<EMurimHeroClip>(Index));
		}
	}
	if (!Missing.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Hero clips missing, the nearest one plays instead: %s"), *Missing);
	}
	Proxy.Prepare(PreparedMesh, Clips, bHasFacts);
}

int32 UMurimHeroAnimInstance::GetClipsInUse() const
{
	return GetProxyOnGameThread<FMurimHeroAnimProxy>().Core.Clips.CountInUse();
}

void UMurimHeroAnimInstance::GetUnusedClips(TArray<FString>& OutLines) const
{
	GetProxyOnGameThread<FMurimHeroAnimProxy>().Core.Clips.ListUnused(OutLines);
}

void UMurimHeroAnimInstance::DriveWith(const FMurimHeroMotion& Motion)
{
	DrivenMotion = Motion;
	bDriven = true;
}

FVector UMurimHeroAnimInstance::FindWind() const
{
	const UWorld* World = GetWorld();
	const UMurimTimeWeatherSubsystem* Weather = World ? World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
	if (!Weather)
	{
		return FVector::ZeroVector;
	}
	const FMurimMpcParameterSnapshot& Now = Weather->GetMpcParameterSnapshot();
	const FVector Along(Now.WindDirection.R, Now.WindDirection.G, 0.0);
	// Two slow waves that never line up, so the gusts do not repeat.
	const double Time = Now.WindTime;
	const double Gust = 0.75 + 0.25 * FMath::Sin(Time * 1.7) * FMath::Sin(Time * 0.61 + 1.0) +
	                    0.35 * Now.WindGustStrength * FMath::Sin(Time * 2.9);
	const double Shelter = Weather->IsCameraSheltered() ? GShelteredWind : 1.0;
	return Along.GetSafeNormal() * (GWindPullCmPerSec2 * FMath::Clamp(Now.WindStrength, 0.0f, 1.0f) * Gust * Shelter);
}

void UMurimHeroAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	const USkeletalMeshComponent* Component = GetSkelMeshComponent();
	const AMurimHeroCharacter* Hero = Cast<AMurimHeroCharacter>(GetOwningActor());
	if (!Component || !PreparedMesh || (!Hero && !bDriven))
	{
		return;
	}
	FMurimHeroFrame Frame;
	Frame.Motion = bDriven ? DrivenMotion : Hero->GetMotion();
	Frame.ComponentToWorld = Component->GetComponentTransform();
	Frame.WindCmPerSec2 = FindWind();
	Frame.Dt = DeltaSeconds;
	Frame.bSnap = bSnapPending;
	bOnPiece = !bDriven && Hero->GetHeroMovement() && Hero->GetHeroMovement()->IsLeavingPiece();
	Frame.OpenAheadCm = !bDriven && Hero->GetHeroMovement() ? Hero->GetHeroMovement()->GetOpenAheadCm() : 0.0;
	Frame.bHop = bOnPiece && !Frame.Motion.bGrounded;
	bSnapPending = false;
	GetProxyOnGameThread<FMurimHeroAnimProxy>().Core.Update(
	    Frame, FMurimHeroWorldFloor(GetWorld(), GetOwningActor(), bOnPiece));
}

void UMurimHeroAnimInstance::NativePostEvaluateAnimation()
{
	Super::NativePostEvaluateAnimation();
	const FMurimHeroAnimCore& Core = GetProxyOnGameThread<FMurimHeroAnimProxy>().Core;
	bPosed = Core.GetResult().bValid;
	Reports[0] = Core.ReportFoot(0);
	Reports[1] = Core.ReportFoot(1);
}

bool UMurimHeroAnimInstance::GetFootContact(bool bLeft, FVector& OutSoleCm) const
{
	const FMurimHeroFootReport& Report = Reports[bLeft ? 0 : 1];
	OutSoleCm = Report.SoleCm;
	return Report.bHeld;
}

bool UMurimHeroAnimInstance::GetFootReport(bool bLeft, FMurimHeroFootReport& Out) const
{
	Out = Reports[bLeft ? 0 : 1];
	if (bPosed)
	{
		FMurimHeroAnimCore::FindFloor(FMurimHeroWorldFloor(GetWorld(), GetOwningActor(), bOnPiece), Out);
	}
	return bPosed;
}
