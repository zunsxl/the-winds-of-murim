#include "Algo/AnyOf.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Misc/PackageName.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentDev.h"
#include "Residents/MurimResidentMaterial.h"
#include "Residents/MurimResidentMoveData.h"
#include "Residents/MurimResidentPlayer.h"
#include "Residents/MurimResidentRig.h"

/** What a resident does with their body, and the things that a clip carries apart from it. */
namespace MurimResidentActorMoves
{
// They are taken up exactly as they were set down, or they would jump into the hands. See GetClear.
constexpr double NearThingsCm = 3.0;
constexpr double NearThingsDeg = 3.0;
constexpr double SnowShare = 0.75;

template <typename TAsset> TAsset* LoadIfThere(const FString& Path)
{
	return FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(Path))
	           ? LoadObject<TAsset>(nullptr, *Path)
	           : nullptr;
}

/** Above the most that any of the 24 reaches (Saved/ResidentMoves/bounds.json). In the stance the mesh's own fit. */
float BoundsFor(EMurimResidentMove Clip)
{
	switch (Clip)
	{
	case EMurimResidentMove::Idle:
		return 1.0f;
	case EMurimResidentMove::LieDown:
	case EMurimResidentMove::Sleep:
	case EMurimResidentMove::GetUp:
		return 3.6f;
	default:
		return MurimResidentMoves::IsGait(Clip) ? 2.3f : 2.9f;
	}
}

/** From the bind pose, in the space of the component. */
FTransform BindOf(const USkeletalMesh& Mesh, FName Joint)
{
	const FReferenceSkeleton& Joints = Mesh.GetRefSkeleton();
	FTransform Out = FTransform::Identity;
	for (int32 Bone = Joints.FindBoneIndex(Joint); Bone != INDEX_NONE; Bone = Joints.GetParentIndex(Bone))
	{
		Out = Out * Joints.GetRefBonePose()[Bone];
	}
	return Out;
}
} // namespace MurimResidentActorMoves

/** Something is taken up, set down or held on the way to this move, as far as this person's own clips go. */
bool AMurimResidentActor::CarriesOnTheWayTo(EMurimResidentMove Move, bool bLeaveThings) const
{
	const auto Carries = [this](EMurimResidentMove Step)
	{
		const FMurimResidentClipSpec* Clip = Facts.Find(Step);
		return Clip &&
		       Algo::AnyOf(Clip->Carry, [](EMurimResidentThing Thing) { return Thing != EMurimResidentThing::None; });
	};
	return Algo::AnyOf(Moves.WayTo(Move, WhatOfThings(Move, bLeaveThings)), [&Carries](EMurimResidentMove Step)
	                   { return Carries(Step) || Carries(FMurimResidentMoveModel::Bare(Step)); });
}

/**
 * Loads what this person ever holds, once. Nobody picks up, puts down or eats with something that cannot be loaded, and
 * such moves are gone from then on. The way out of a seat, a bed or a load stays, or they would be caught in it.
 */
void AMurimResidentActor::PrepareThings()
{
	UMurimResidentAnimInstance* Anim = GetAnim();
	if (bThingsReady || !Anim)
	{
		return;
	}
	bThingsReady = true;
	const bool bFree = Moves.CanLeave() && !Moves.HasThingsOff() && !Moves.HoldsBundle();
	TArray<FString> Missing;
	for (int32 Index = Facts.Clips.Num() - 1; Index >= 0; --Index)
	{
		const FMurimResidentClipSpec& Clip = Facts.Clips[Index];
		bool bLacks = false;
		for (const EMurimResidentThing Thing : Clip.Carry)
		{
			bLacks |= Thing != EMurimResidentThing::None && !FetchThing(Thing);
		}
		const bool bWayOut = Clip.Move == EMurimResidentMove::StandUp || Clip.Move == EMurimResidentMove::GetUp ||
		                     Clip.Move == EMurimResidentMove::PutOn || Clip.Move == EMurimResidentMove::PutDown;
		if (bLacks && (bFree || !bWayOut))
		{
			Missing.Add(MurimResidentMoves::NameOf(Clip.Move));
			Anim->ForgetClip(Clip.Move);
			Facts.Clips.RemoveAt(Index);
		}
	}
	if (!Missing.IsEmpty())
	{
		WarnOfMissing(Missing);
		Moves.Relearn(ReadLengths());
	}
}

FTransform AMurimResidentActor::UnbindOf(FName Joint) const
{
	const USkeletalMesh* Shape = Mesh->GetSkeletalMeshAsset();
	return Shape ? MurimResidentActorMoves::BindOf(*Shape, Joint).Inverse() : FTransform::Identity;
}

void AMurimResidentActor::WarnOfMissing(const TArray<FString>& Missing) const
{
	UE_LOG(LogMurimGame, Warning, TEXT("%s goes without these moves: %s"), *FMurimResidentsConfig::NameOf(Resident.Id),
	       *FString::Join(Missing, TEXT(", ")));
}

FMurimResidentMoveLengths AMurimResidentActor::ReadLengths() const
{
	const UMurimResidentAnimInstance* Anim = GetAnim();
	FMurimResidentMoveLengths Lengths;
	for (int32 Index = 0; Anim && Index < static_cast<int32>(EMurimResidentMove::Count); ++Index)
	{
		const EMurimResidentMove Move = static_cast<EMurimResidentMove>(Index);
		Lengths.Sec[Index] = Anim->GetLengthSec(Move);
		const FMurimResidentClipSpec* Clip = Facts.Find(Move);
		Lengths.bAside[Index] = Clip && Clip->bAside;
		if (Clip && Move == EMurimResidentMove::Loaded)
		{
			for (const EMurimResidentThing Thing : Clip->Carry)
			{
				Lengths.bLoadedNeedsBundle |= Thing == EMurimResidentThing::Bundle;
			}
		}
	}
	Lengths.bDoze = Facts.bDoze;
	return Lengths;
}

void AMurimResidentActor::LearnMoves(const FMurimResidentMoves& InMoves)
{
	UMurimResidentAnimInstance* Anim = GetAnim();
	if (!Anim)
	{
		return;
	}
	Facts = InMoves;
	bThingsReady = false;
	Anim->ForgetClips();
	Facts.Id = Resident.Id;
	TArray<FString> Missing;
	TArray<FString> Stale;
	for (int32 Index = Facts.Clips.Num() - 1; Index >= 0; --Index)
	{
		const FMurimResidentClipSpec& Clip = Facts.Clips[Index];
		const FString Path = FMurimResidentMoveData::ClipPath(Resident.Id, Clip.Move);
		if (!Anim->AddClip(Clip, MurimResidentActorMoves::LoadIfThere<UAnimSequence>(Path)))
		{
			Missing.Add(MurimResidentMoves::NameOf(Clip.Move));
			Facts.Clips.RemoveAt(Index);
		}
		else if (FMath::Abs(Anim->GetLengthSec(Clip.Move) * 30.0 - Clip.Frames) > 1.5)
		{
			Stale.Add(MurimResidentMoves::NameOf(Clip.Move)); // Clips and file come from different runs
		}
	}
	if (!Missing.IsEmpty())
	{
		WarnOfMissing(Missing);
	}
	if (!Stale.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("%s has clips of another length than ResidentMoves.json says: %s"),
		       *FMurimResidentsConfig::NameOf(Resident.Id), *FString::Join(Stale, TEXT(", ")));
	}
	Moves.Configure(ReadLengths());
	PlayedSerial = Moves.GetSerial();
	ShowThings(nullptr);
}

bool AMurimResidentActor::CanDo(EMurimResidentMove Move) const
{
	const UMurimResidentAnimInstance* Anim = GetAnim();
	return Move == EMurimResidentMove::Idle || (Anim && Anim->GetLengthSec(Move) > 0.0);
}

bool AMurimResidentActor::CanAsk(EMurimResidentMove Move) const
{
	return Moves.CanAsk(Move, WhatOfThings(Move));
}

/** The clip follows the rules as soon as they have moved on. */
void AMurimResidentActor::SyncMove()
{
	UMurimResidentAnimInstance* Anim = GetAnim();
	if (!Anim || Moves.GetSerial() == PlayedSerial)
	{
		return;
	}
	PlayedSerial = Moves.GetSerial();
	const EMurimResidentMove Clip = Moves.GetClip();
	if (Clip == EMurimResidentMove::TakeOff)
	{
		ThingsStandCm = GetActorLocation();
		ThingsYawDeg = GetActorRotation().Yaw;
	}
	if (Anim->GetMove() == EMurimResidentMove::TakeOff || Anim->GetMove() == EMurimResidentMove::PutDown)
	{
		Anim->CatchUp(); // What the hands let go of stands where the clip ends, also when nobody was watching
	}
	Anim->Play(Clip, Moves.GetSeconds());
	ShowThings(Facts.Find(Clip));
	SpreadGround(Clip);
	Mesh->SetBoundsScale(MurimResidentActorMoves::BoundsFor(Clip));
	RefreshSoleContact();
}

bool AMurimResidentActor::Do(EMurimResidentMove Move, bool bLeaveThings)
{
	if (!bThingsReady && CarriesOnTheWayTo(Move, bLeaveThings))
	{
		PrepareThings();
	}
	const bool bPutsOn = Move == EMurimResidentMove::PutOn;
	const bool bDone = !(bPutsOn && !AreThingsNear()) && Moves.Ask(Move, WhatOfThings(Move, bLeaveThings));
	SyncMove();
	return bDone;
}

bool AMurimResidentActor::AreThingsNear() const
{
	using namespace MurimResidentActorMoves;
	return FVector::Dist(ThingsStandCm, GetActorLocation()) < NearThingsCm && // Not a storey below either
	       FMath::Abs(FMath::FindDeltaAngleDegrees(ThingsYawDeg, GetActorRotation().Yaw)) < NearThingsDeg;
}

bool AMurimResidentActor::WantsThings() const
{
	const FMurimResidentClipSpec* Gait = Facts.Find(GetGait());
	return Moves.HasThingsOff() && !bLeavesThings && !(Gait && Gait->bAside);
}

EMurimResidentThings AMurimResidentActor::WhatOfThings(EMurimResidentMove Goal, bool bLeaveThings) const
{
	if (!Moves.HasThingsOff())
	{
		return EMurimResidentThings::TakeAlong;
	}
	// Left behind on a way, but nobody works or salutes with a tool that is not there.
	if ((bLeaveThings || bLeavesThings) && (MurimResidentMoves::IsGait(Goal) || Goal == EMurimResidentMove::Idle))
	{
		return EMurimResidentThings::Leave;
	}
	return AreThingsNear() ? EMurimResidentThings::TakeAlong : EMurimResidentThings::OutOfReach;
}

bool AMurimResidentActor::Stumble(EMurimResidentMove Way)
{
	const bool bDone = Moves.Stumble(Way);
	SyncMove();
	return bDone;
}

void AMurimResidentActor::SkipTo(double Seconds)
{
	Moves.SkipTo(Seconds);
	if (UMurimResidentAnimInstance* Anim = GetAnim())
	{
		Anim->SkipTo(Moves.GetSeconds());
	}
}

void AMurimResidentActor::Rest()
{
	Moves.Rest();
	SyncMove();
}

void AMurimResidentActor::StepMoves(double DeltaSeconds)
{
	Moves.Step(DeltaSeconds);
	if (UMurimResidentAnimInstance* Anim = GetAnim())
	{
		Anim->CountUnposed(DeltaSeconds);
	}
	const int32 Before = PlayedSerial;
	SyncMove();
	const FMurimResidentClipSpec* Clip = Facts.Find(Moves.GetClip());
	const bool bHandsArrive = bHandsOnTheWay && !AreHandsOnTheWay();
	const bool bSwitch = Clip && Clip->Aside.To01 > 0.0 && AreThingsApart(Clip) != bThingsApart;
	if (Before == PlayedSerial && Clip && (bHandsArrive || bSwitch))
	{
		ShowThings(Clip); // Body and thing stand in the same place at this moment
	}
}

void AMurimResidentActor::SetContinuousPose(bool bContinuous)
{
	Mesh->VisibilityBasedAnimTickOption = bContinuous ? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
	                                                  : EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	Mesh->bEnableUpdateRateOptimizations = !bContinuous;
}

void AMurimResidentActor::ResetMoves()
{
	Moves.Reset();
	Mesh->bEnableUpdateRateOptimizations =
	    Mesh->VisibilityBasedAnimTickOption == EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	PlayedSerial = Moves.GetSerial();
	WantedGait = EMurimResidentMove::Walk;
	bLeavesThings = false;
	SetSeatTop(FVector::ZeroVector, FVector2D::ZeroVector, 0.0);
	SetBodyHeight(0.0);
	Mesh->SetBoundsScale(1.0f);
	ShowThings(nullptr);
	if (UStaticMeshComponent* Bundle = GetThing(EMurimResidentThing::Bundle))
	{
		Bundle->SetVisibility(false);
	}
	if (UMurimResidentAnimInstance* Anim = GetAnim())
	{
		Anim->ResetWalk();
	}
}

void AMurimResidentActor::SetWayAhead(double StopInCm, double YawLeftDeg)
{
	if (UMurimResidentAnimInstance* Anim = GetAnim())
	{
		Anim->SetWayAhead(StopInCm, YawLeftDeg);
	}
}

bool AMurimResidentActor::IsHeld() const
{
	return Mesh->bPauseAnims;
}

void AMurimResidentActor::SetGait(EMurimResidentMove Gait)
{
	Gait = MurimResidentMoves::WithThings(Gait); // Free hands only choose the clip. The rules know the gait itself
	if (!MurimResidentMoves::IsGait(Gait) || Gait == WantedGait)
	{
		return;
	}
	WantedGait = Gait;
	if (!CanDo(Gait))
	{
		UE_LOG(LogMurimGame, Log, TEXT("%s has no %s clip yet and walks as usual"),
		       *FMurimResidentsConfig::NameOf(Resident.Id), MurimResidentMoves::NameOf(Gait));
	}
	if (MurimResidentMoves::IsGait(Moves.GetMove()))
	{
		Do(GetGait());
	}
}

/** With the bundle in the arms there is only one way to walk. */
EMurimResidentMove AMurimResidentActor::GetGait() const
{
	if (Moves.HoldsBundle() && CanDo(EMurimResidentMove::Loaded))
	{
		return EMurimResidentMove::Loaded;
	}
	return Moves.CanAsk(WantedGait, WhatOfThings(WantedGait)) ? WantedGait : EMurimResidentMove::Walk;
}

bool AMurimResidentActor::HasOwnLoad() const
{
	switch (Resident.Id)
	{
	case 1:
	case 2:
	case 6:
	case 7:
	case 8:
	case 13:
	case 17:
	case 20:
	case 21:
		return !Moves.HasThingsOff();
	default:
		return false;
	}
}

double AMurimResidentActor::GetPaceCmPerSec(bool bSnow) const
{
	using namespace MurimResidentActorMoves;
	const UMurimResidentAnimInstance* Anim = GetAnim();
	const EMurimResidentMove Wanted = GetGait();
	const double Stride = Anim ? Anim->GetCycleCm(Moves.ClipFor(Wanted)) * Mesh->GetRelativeScale3D().Z : 0.0;
	// Without load and tools another clip plays, but the frail stay slow and snow stays deep.
	double Pace = FMath::Min(MurimResidentMoves::PaceCmPerSec(Wanted, HasOwnLoad()),
	                         Stride * FMurimResidentPlayer::MostCyclesPerSec);
	if (bSnow && Wanted != EMurimResidentMove::Snow)
	{
		Pace *= SnowShare;
	}
	return Pace;
}

bool AMurimResidentActor::GetReadyToWalk()
{
	const EMurimResidentMove Gait = GetGait();
	if (Moves.IsReadyFor(Gait, WhatOfThings(Gait)))
	{
		return true;
	}
	return Do(Gait) && MurimResidentMoves::IsGait(Moves.GetMove()) && !Moves.IsBusy();
}

void AMurimResidentActor::SetWalkingSpeed(double SpeedCmPerSec, double StrideShare)
{
	UMurimResidentAnimInstance* Anim = GetAnim();
	if (!Anim)
	{
		return;
	}
	const double Speed =
	    FMath::IsFinite(SpeedCmPerSec) && GetWalkCycleCm() > 0.0 ? FMath::Max(0.0, SpeedCmPerSec) : 0.0;
	if (Speed > 0.0)
	{
		Do(GetGait());
	}
	else if (MurimResidentMoves::IsGait(Moves.GetMove()))
	{
		Do(EMurimResidentMove::Idle);
	}
	Anim->SetWalkingSpeed(Speed, StrideShare);
	// A stationary actor may be taking hold of gear. A skipped pose there attaches it to the previous hand pose.
	Mesh->bEnableUpdateRateOptimizations =
	    Speed == 0.0 && Mesh->VisibilityBasedAnimTickOption == EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	RefreshSoleContact(); // Also after a turn or a move back to the starting place
}

// --- Things --------------------------------------------------------------------------------------------------------

void AMurimResidentActor::SetSeatTop(const FVector& MiddleCm, const FVector2D& HalfCm, double YawDeg)
{
	using namespace MurimResidentMaterial;
	const double Values[] = {MiddleCm.Z, MiddleCm.X, MiddleCm.Y, HalfCm.X, HalfCm.Y, YawDeg};
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(Values); ++Index)
	{
		Mesh->SetCustomPrimitiveDataFloat(SeatSlot + Index, static_cast<float>(Values[Index]));
	}
}

/**
 * Sleeves and coat tails that hang down while somebody bends to the ground lie on it, by the same rule as on a seat.
 * The shoes stand a hair above that height, so they stay as they are.
 */
void AMurimResidentActor::SpreadGround(EMurimResidentMove Clip)
{
	constexpr double UnderSoleCm = 0.4;
	constexpr double HalfCm = 150.0;
	const bool bBends = Clip == EMurimResidentMove::PickUp || Clip == EMurimResidentMove::PutDown ||
	                    Clip == EMurimResidentMove::TakeOff || Clip == EMurimResidentMove::PutOn;
	if (bBends)
	{
		SetSeatTop(GetActorLocation() - FVector(0.0, 0.0, UnderSoleCm), FVector2D(HalfCm, HalfCm),
		           GetActorRotation().Yaw);
	}
	else if (bOnGround)
	{
		SetSeatTop(FVector::ZeroVector, FVector2D::ZeroVector, 0.0);
	}
	bOnGround = bBends;
}

void AMurimResidentActor::ShowSurfaceHelp(float Share01)
{
#if !UE_BUILD_SHIPPING
	Share01 = MurimResidentDev::HasSurfaceHelp() ? Share01 : 0.0f;
#endif
	SurfaceHelp01 = Share01;
	Mesh->SetCustomPrimitiveDataFloat(MurimResidentMaterial::SlimSlot, Share01);
	for (UStaticMeshComponent* Piece : Things)
	{
		if (Piece && Piece->GetAttachParent())
		{
			Piece->SetCustomPrimitiveDataFloat(MurimResidentMaterial::SlimSlot, Share01);
		}
	}
}

UStaticMeshComponent* AMurimResidentActor::GetThing(EMurimResidentThing Thing) const
{
	const int32 Index = static_cast<int32>(Thing);
	return Things.IsValidIndex(Index) ? Things[Index].Get() : nullptr;
}

UStaticMeshComponent* AMurimResidentActor::FetchThing(EMurimResidentThing Thing)
{
	const int32 Index = static_cast<int32>(Thing);
	if (UStaticMeshComponent* Known = GetThing(Thing))
	{
		return Known;
	}
	if (Thing == EMurimResidentThing::None || (MissingThings & (1u << Index)) != 0)
	{
		return nullptr;
	}
	UStaticMesh* Shape =
	    MurimResidentActorMoves::LoadIfThere<UStaticMesh>(FMurimResidentMoveData::ThingPath(Resident.Id, Thing));
	if (!Shape)
	{
		MissingThings |= 1u << Index;
		UE_LOG(LogMurimGame, Warning, TEXT("%s has no mesh for %s"), *FMurimResidentsConfig::NameOf(Resident.Id),
		       MurimResidentMoves::NameOf(Thing));
		return nullptr;
	}
	auto* Piece = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
	Piece->SetMobility(EComponentMobility::Movable);
	Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Piece->SetGenerateOverlapEvents(false);
	Piece->SetCanEverAffectNavigation(false);
	Piece->SetAffectDistanceFieldLighting(false);
	Piece->SetAffectDynamicIndirectLighting(false);
	Piece->SetStaticMesh(Shape);
	Piece->SetCustomPrimitiveDataFloat(MurimResidentMaterial::ExposureSlot, Exposure < 0.0f ? 1.0f : Exposure);
	if (Thing >= EMurimResidentThing::Left)
	{
		// A piece may first appear long after ApplyLook. Shared props have no resident-specific cuts.
		const TArray<float>& Slots = Mesh->GetCustomPrimitiveData().Data;
		constexpr int32 First = MurimResidentMaterial::LookSlot;
		constexpr int32 Count = MurimResidentMaterial::LookCount;
		if (Slots.Num() >= First + Count)
		{
			Piece->SetCustomPrimitiveDataFloatArray(First, TConstArrayView<float>(Slots.GetData() + First, Count));
		}
	}
	Piece->SetupAttachment(Mesh);
	Piece->SetVisibility(false); // Until somebody holds it
	Piece->RegisterComponent();
	Things.SetNum(static_cast<int32>(EMurimResidentThing::Count));
	Things[Index] = Piece;
	return Piece;
}

/** Own things were cut from the whole person, so they undo the joint's bind pose. Shared ones start at the joint. */
void AMurimResidentActor::HoldThing(EMurimResidentThing Thing, EMurimResidentCarrier Carrier)
{
	UStaticMeshComponent* Piece = FetchThing(Thing);
	const USkeletalMesh* Shape = Mesh->GetSkeletalMeshAsset();
	if (!Piece || !Shape)
	{
		return;
	}
	const FName Joint(MurimResidentMoves::JointOf(Carrier));
	const FTransform Unbind = MurimResidentActorMoves::BindOf(*Shape, Joint).Inverse();
	Piece->AttachToComponent(Mesh, FAttachmentTransformRules::KeepRelativeTransform, Joint);
	Piece->SetRelativeTransform(Thing >= EMurimResidentThing::Left ? Unbind : FTransform(Unbind.GetRotation()));
	if (const FTransform* Place = Stations.Find(Thing))
	{
		GetAnim()->ReachFrom(Thing, *Place, Piece->GetRelativeTransform());
	}
	Piece->SetCustomPrimitiveDataFloat(MurimResidentMaterial::ExposureSlot, Exposure < 0.0f ? 1.0f : Exposure);
	Piece->SetCustomPrimitiveDataFloat(MurimResidentMaterial::SlimSlot, SurfaceHelp01);
	Piece->SetVisibility(true);
}

/** Whether load and tools are drawn as things of their own at this moment of the clip, or lie on the ground. */
bool AMurimResidentActor::AreThingsApart(const FMurimResidentClipSpec* Clip) const
{
	if (Clip && Clip->Aside.To01 > 0.0)
	{
		const UMurimResidentAnimInstance* Anim = GetAnim();
		const double Length = Anim ? Anim->GetLengthSec(Clip->Move) : 0.0;
		const double Share = Length > 0.0 ? FMath::Min(1.0, Moves.GetSeconds() / Length) : 0.0;
		return Share >= Clip->Aside.From01 && Share <= Clip->Aside.To01;
	}
	return Moves.HasThingsOff() || (Clip && Clip->bAside);
}

/** Bowl, chopsticks and broom come into sight with the hands around them and never before. */
bool AMurimResidentActor::AreHandsOnTheWay() const
{
	const UMurimResidentAnimInstance* Anim = GetAnim();
	return Anim && MurimResidentMoves::IsLoop(Moves.GetMove()) && Anim->IsBlending();
}

/** Own things only while they are apart from the body, shared ones as soon as the hands are around them. */
bool AMurimResidentActor::IsInHand(EMurimResidentThing Thing) const
{
	if (Thing >= EMurimResidentThing::Left)
	{
		return bThingsApart;
	}
	const UStaticMeshComponent* Known = GetThing(Thing);
	return Thing != EMurimResidentThing::None && (!bHandsOnTheWay || (Known && Known->IsVisible()));
}

void AMurimResidentActor::KeepThingAt(EMurimResidentThing Thing, const FTransform& Place)
{
	if (auto* Piece = FetchThing(Thing))
	{
		Stations.Add(Thing, Place);
		Piece->SetVisibility(true);
		LetGo(Thing);
	}
}

/** What a hand has set down stays there: own things until they are taken up, a bundle until the next one. */
void AMurimResidentActor::LetGo(EMurimResidentThing Thing)
{
	UStaticMeshComponent* Piece = GetThing(Thing);
	const bool bOwn = Thing >= EMurimResidentThing::Left;
	const bool bBundle = Thing == EMurimResidentThing::Bundle;
	if (!Piece || !Piece->IsVisible())
	{
		return;
	}
	if (const FTransform* Place = Stations.Find(Thing))
	{
		if (Piece->GetAttachParent())
		{
			Piece->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
		}
		Piece->SetWorldTransform(*Place);
		// The three household items stay under a roof while the owner is outdoors.
		Piece->SetCustomPrimitiveDataFloat(MurimResidentMaterial::ExposureSlot, 0.0f);
		Piece->SetCustomPrimitiveDataFloat(MurimResidentMaterial::SlimSlot, 0.0f);
		return;
	}
	// Towards the end of putting them on the body draws them again, and nothing of them stays on the ground.
	if (bOwn ? bThingsApart : (bBundle && !Moves.HoldsBundle()))
	{
		Piece->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
		Piece->SetCustomPrimitiveDataFloat(MurimResidentMaterial::SlimSlot, 0.0f); // It stands where it is seen
		return;
	}
	Piece->SetVisibility(false);
}

void AMurimResidentActor::ShowThings(const FMurimResidentClipSpec* Clip)
{
	bHandsOnTheWay = AreHandsOnTheWay();
	bThingsApart = AreThingsApart(Clip);
	Mesh->SetCustomPrimitiveDataFloat(MurimResidentMaterial::AsideSlot,
	                                  bThingsApart ? static_cast<float>(Resident.Id) : 0.0f);
	uint32 Held = 0;
	for (int32 Index = 0; Clip && Index < static_cast<int32>(EMurimResidentCarrier::Count); ++Index)
	{
		if (const EMurimResidentThing Thing = Clip->Carry[Index]; IsInHand(Thing))
		{
			HoldThing(Thing, static_cast<EMurimResidentCarrier>(Index));
			Held |= 1u << static_cast<int32>(Thing);
		}
	}
	for (int32 Index = 0; Index < Things.Num(); ++Index)
	{
		if ((Held & (1u << Index)) == 0)
		{
			LetGo(static_cast<EMurimResidentThing>(Index));
		}
	}
}
