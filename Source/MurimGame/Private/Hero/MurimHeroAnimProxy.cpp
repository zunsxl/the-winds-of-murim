#include "Hero/MurimHeroAnimProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AttributesRuntime.h"
#include "BoneContainer.h"
#include "CollisionQueryParams.h"
#include "Components/PrimitiveComponent.h"
#include "Core/MurimConstants.h"
#include "Engine/HitResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Hero/MurimHeroAnimInstance.h"
#include "Hero/MurimHeroSurface.h"

namespace
{
/** Reads one clip into a pose indexed by the mesh's bones. Bones the clip or detail level leaves out are untouched. */
void ReadClip(const UAnimSequence& Sequence, double Time01, FAnimationPoseData& Data, TArray<FTransform>& OutLocal)
{
	FCompactPose& Pose = Data.GetPose();
	Pose.ResetToRefPose();
	const double Length = Sequence.GetPlayLength();
	Sequence.GetAnimationPose(Data, FAnimExtractContext(FMath::Clamp(Time01, 0.0, 1.0) * Length));
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (const FCompactPoseBoneIndex Bone : Pose.ForEachBoneIndex())
	{
		const int32 MeshBone = Bones.MakeMeshPoseIndex(Bone).GetInt();
		if (OutLocal.IsValidIndex(MeshBone))
		{
			OutLocal[MeshBone] = Pose[Bone];
		}
	}
}
} // namespace

bool FMurimHeroWorldFloor::Trace(const FVector& From, const FVector& To, FHitResult& OutHit) const
{
	if (!World)
	{
		return false;
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroFeet), true, Hero); // true reads the drawn triangles
	for (int32 Try = 0; Try < 3; ++Try)
	{
		if (!World->LineTraceSingleByChannel(OutHit, From, To, ECC_Pawn, Params))
		{
			return false;
		}
		const EMurimHeroSurface Surface = FMurimHeroSurface::Classify(OutHit.GetComponent());
		const bool bPiece = bOnPiece && Surface == EMurimHeroSurface::Furniture;
		if (bPiece || Surface == EMurimHeroSurface::Structure || Surface == EMurimHeroSurface::Other)
		{
			return true;
		}
		Params.AddIgnoredComponent(OutHit.GetComponent());
	}
	return false;
}

namespace
{
constexpr double FloorCacheInvCellCm = 0.5; // 2.0 cm hash bucket; exact XY match required before reuse
constexpr double FloorCacheExactXyTolSqCm = 0.05 * 0.05; // 0.5 mm: reuse only the same traced vertical ray
constexpr double FloorCacheHitTopMarginCm = 0.1;

uint32 HashFloorCell(int32 CellX, int32 CellY)
{
	return (static_cast<uint32>(CellX) * 73856093u) ^ (static_cast<uint32>(CellY) * 19349663u);
}

bool IsSameFloorQueryXY(const FVector& AtCm, double EntryX, double EntryY)
{
	return FMath::Square(AtCm.X - EntryX) + FMath::Square(AtCm.Y - EntryY) <= FloorCacheExactXyTolSqCm;
}
} // namespace

bool FMurimHeroWorldFloor::LookupCachedTop(const FFloorQuerySpan& Span, FFloorHitResult& OutResult) const
{
	const int32 CellX = FMath::FloorToInt32(Span.AtCm.X * FloorCacheInvCellCm);
	const int32 CellY = FMath::FloorToInt32(Span.AtCm.Y * FloorCacheInvCellCm);
	const uint32 Base = HashFloorCell(CellX, CellY);
	for (int32 Probe = 0; Probe < CacheProbeSteps; ++Probe)
	{
		const int32 Slot = static_cast<int32>((Base + Probe) & CacheMask);
		if (!CacheOccupied[Slot])
		{
			return false;
		}
		const FFloorCacheEntry& Entry = CacheEntries[Slot];
		if (Entry.CellX != CellX || Entry.CellY != CellY || !IsSameFloorQueryXY(Span.AtCm, Entry.QueryX, Entry.QueryY))
		{
			continue;
		}
		if (Entry.bHit)
		{
			// Strict vertical containment on the same XY ray: the cached trace already proved [Entry.TopZ, Entry.OutCm.Z]
			// is empty above the hit surface, so any sub-window starting at or below Entry.TopZ and strictly above
			// Entry.OutCm.Z while reaching at or below Entry.OutCm.Z must hit the exact same surface.
			const bool bContainsHit = Span.TopZ <= Entry.TopZ &&
			                          Span.TopZ > Entry.OutCm.Z + FloorCacheHitTopMarginCm &&
			                          Span.BotZ <= Entry.OutCm.Z;
			if (bContainsHit)
			{
				OutResult = FFloorHitResult{Entry.OutCm, Entry.OutNormal, true};
				return true;
			}
		}
		else if (Span.TopZ <= Entry.TopZ && Span.BotZ >= Entry.BotZ)
		{
			OutResult = FFloorHitResult{};
			return true;
		}
	}
	return false;
}

void FMurimHeroWorldFloor::StoreCachedTop(const FFloorQuerySpan& Span, const FFloorHitResult& Result) const
{
	const int32 CellX = FMath::FloorToInt32(Span.AtCm.X * FloorCacheInvCellCm);
	const int32 CellY = FMath::FloorToInt32(Span.AtCm.Y * FloorCacheInvCellCm);
	const uint32 Base = HashFloorCell(CellX, CellY);
	int32 TargetSlot = static_cast<int32>(Base & CacheMask);
	for (int32 Probe = 0; Probe < CacheProbeSteps; ++Probe)
	{
		const int32 Slot = static_cast<int32>((Base + Probe) & CacheMask);
		if (!CacheOccupied[Slot] ||
		    (CacheEntries[Slot].CellX == CellX && CacheEntries[Slot].CellY == CellY &&
		     IsSameFloorQueryXY(Span.AtCm, CacheEntries[Slot].QueryX, CacheEntries[Slot].QueryY)))
		{
			TargetSlot = Slot;
			break;
		}
	}
	CacheOccupied[TargetSlot] = 1;
	CacheEntries[TargetSlot] = FFloorCacheEntry{CellX, CellY, Span.AtCm.X, Span.AtCm.Y, Span.TopZ, Span.BotZ,
	                                            Result.OutCm, Result.OutNormal, Result.bHit};
}

bool FMurimHeroWorldFloor::FindTop(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm,
                                   FVector& OutNormal) const
{
	const FFloorQuerySpan Span{AtCm, AtCm.Z + UpCm, AtCm.Z - DownCm};
	FFloorHitResult Cached;
	if (LookupCachedTop(Span, Cached))
	{
		if (Cached.bHit)
		{
			OutCm = Cached.OutCm;
			OutNormal = Cached.OutNormal;
		}
		return Cached.bHit;
	}
	FHitResult Hit;
	const bool bTraced = Trace(FVector(AtCm.X, AtCm.Y, Span.TopZ), FVector(AtCm.X, AtCm.Y, Span.BotZ), Hit);
	if (!bTraced)
	{
		StoreCachedTop(Span, FFloorHitResult{});
		return false;
	}
	if (Hit.bStartPenetrating)
	{
		return false;
	}
	OutCm = Hit.ImpactPoint;
	OutNormal = Hit.ImpactNormal.Z < 0.0 ? -Hit.ImpactNormal : Hit.ImpactNormal;
	StoreCachedTop(Span, FFloorHitResult{OutCm, OutNormal, true});
	return true;
}

double FMurimHeroWorldFloor::ClearLength(const FVector& FromCm, const FVector& ToCm, double RadiusCm) const
{
	const double Whole = FVector::Dist(FromCm, ToCm);
	const UPrimitiveComponent* const Body = Hero ? Cast<UPrimitiveComponent>(Hero->GetRootComponent()) : nullptr;
	if (!World || !Body)
	{
		return Whole;
	}
	// The hulls and not the drawn triangles, and by the rules her body moves by: a shut door or a lamp post stops her
	// as well as a wall.
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroWalls), false, Hero);
	FCollisionResponseParams Rules;
	Body->InitSweepCollisionParams(Params, Rules);
	const FCollisionShape Ball = FCollisionShape::MakeSphere(static_cast<float>(RadiusCm));
	FHitResult Hit;
	const bool bMeets = World->SweepSingleByChannel(Hit, FromCm, ToCm, FQuat::Identity, Body->GetCollisionObjectType(),
	                                                Ball, Params, Rules);
	return bMeets && !Hit.bStartPenetrating ? FMath::Min(Whole, Hit.Distance + RadiusCm) : Whole;
}

void FMurimHeroAnimProxy::Prepare(const USkeletalMesh* Mesh, const TArray<TObjectPtr<UAnimSequence>>& Sequences,
                                  bool bHasFacts)
{
	const FReferenceSkeleton& Joints = Mesh->GetRefSkeleton();
	TArray<FName> Names;
	TArray<int32> Parents;
	for (int32 Bone = 0; Bone < Joints.GetNum(); ++Bone)
	{
		Names.Add(Joints.GetBoneName(Bone));
		Parents.Add(Joints.GetParentIndex(Bone));
	}
	FMurimHeroRig Rig;
	if (!Rig.Build(Names, Parents, Joints.GetRefBonePose()))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("%s lacks the hero's leg, hip or head joints. Feet are not placed."),
		       *Mesh->GetName());
	}
	TArray<FBoneIndexType> All;
	for (int32 Bone = 0; Bone < Joints.GetNum(); ++Bone)
	{
		All.Add(static_cast<FBoneIndexType>(Bone));
	}
	FBoneContainer Bones;
	Bones.InitializeTo(All, UE::Anim::FCurveFilterSettings(UE::Anim::ECurveFilterMode::DisallowAll), *Mesh);
	for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
	{
		Core.Clips.bLoaded[Index] = bHasFacts && Sequences.IsValidIndex(Index) && Sequences[Index] != nullptr;
	}
	Core.Prepare(Rig,
	             [&Bones, &Sequences](EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal)
	             {
		             FMemMark Mark(FMemStack::Get());
		             FCompactPose Pose;
		             Pose.SetBoneContainer(&Bones);
		             FBlendedCurve Curve;
		             Curve.InitFrom(Bones);
		             UE::Anim::FStackAttributeContainer Attributes;
		             FAnimationPoseData Data(Pose, Curve, Attributes);
		             ReadClip(*Sequences[static_cast<int32>(Clip)], Time01, Data, OutLocal);
	             });
}

bool FMurimHeroAnimProxy::Evaluate(FPoseContext& Output)
{
	const UMurimHeroAnimInstance* Instance = Cast<UMurimHeroAnimInstance>(GetAnimInstanceObject());
	if (!Instance || Core.GetPoser().GetRig().Num() == 0)
	{
		Output.ResetToRefPose();
		return true;
	}
	Core.Evaluate(
	    [&Output, Instance](EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal)
	    {
		    if (const UAnimSequence* Sequence = Instance->GetClip(static_cast<int32>(Clip)))
		    {
			    FPoseContext Sampled(Output);
			    FAnimationPoseData Data(Sampled);
			    ReadClip(*Sequence, Time01, Data, OutLocal);
		    }
	    });
	const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
	const TArray<FTransform>& Local = Core.GetPoser().GetLocal();
	for (const FCompactPoseBoneIndex Bone : Output.Pose.ForEachBoneIndex())
	{
		const int32 MeshBone = Bones.MakeMeshPoseIndex(Bone).GetInt();
		if (Local.IsValidIndex(MeshBone))
		{
			Output.Pose[Bone] = Local[MeshBone];
		}
	}
	return true;
}
