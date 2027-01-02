#include "Residents/MurimFooting.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimGameMode.h"
#include "Engine/HitResult.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroSurface.h"
#include "MurimFootpaths.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace MurimFooting
{
constexpr float SoleProbeCm = 1.5f;
// Raise the underside over the next nosing while keeping the head at full height.
constexpr float ToeCm = 22.0f;
constexpr float HalfCm = FMurimFooting::HalfHeightCm - ToeCm * 0.5f;
const FVector Centre(0.0, 0.0, HalfCm + ToeCm);

bool SupportsFeet(const UPrimitiveComponent* Surface)
{
	const EMurimHeroSurface Kind = FMurimHeroSurface::Classify(Surface);
	if (Kind != EMurimHeroSurface::Structure)
	{
		return false;
	}
	const auto* Mesh = Cast<UStaticMeshComponent>(Surface);
	if (!Mesh || !Mesh->GetStaticMesh())
	{
		return false;
	}
	static const FName Boats[] = {TEXT("SM_Skiff"), TEXT("SM_Lighter"), TEXT("SM_Ferry"), TEXT("SM_Junk")};
	const FName Name = Mesh->GetStaticMesh()->GetFName();
	for (const FName Boat : Boats)
	{
		if (Name == Boat)
		{
			return false;
		}
	}
	return true;
}
} // namespace MurimFooting

FMurimFooting::FMurimFooting(const UWorld& InWorld, const AActor* Walker, bool bSurvey)
    : World(InWorld), Query(SCENE_QUERY_STAT(MurimFooting), false, Walker)
{
	// The inspection lens sweeps for its own movement. It cannot occupy a stair or a resident's stop.
	Response.CollisionResponse.SetResponse(ECC_MurimGhostCamera, ECR_Ignore);
	if (bSurvey)
	{
		Response.CollisionResponse.SetResponse(ECC_MurimDoorLeaf, ECR_Ignore);
		return;
	}
	Doors = World.GetSubsystem<UMurimDoorRegistrySubsystem>();
	const auto* Mode = World.GetAuthGameMode<AMurimGameMode>();
	const AMurimHeroCharacter* Hero = Mode ? Mode->GetHero() : nullptr;
	if (Hero && !Hero->GetActorEnableCollision())
	{
		// Inspection parks the hero with collision disabled. She returns to the very same place.
		const FMurimDoorBody Body = Hero->GetDoorBody();
		ParkedFeet = Body.FeetCm;
		ParkedRadius = Body.RadiusCm;
		ParkedHeight = Body.HeightCm;
	}
}

FMurimFooting::FMurimFooting(const AActor& Walker, const FMurimFootpaths& InPaths)
    : FMurimFooting(*Walker.GetWorld(), &Walker)
{
	Paths = &InPaths;
}

FMurimFooting FMurimFooting::ForPassingPlan(const AActor& Companion) const
{
	FMurimFooting Plan(*this);
	Plan.IgnoreVacating(Companion);
	return Plan;
}

void FMurimFooting::IgnoreVacating(const AActor& Person)
{
	Query.AddIgnoredActor(&Person);
}

void FMurimFooting::IgnoreInstances(const UInstancedStaticMeshComponent& Batch, const TSet<int32>& Seats,
                                    const FVector& Place)
{
	constexpr double NearCm = 400.0;
	Query.AddIgnoredComponent(&Batch);
	const TArray<FBodyInstance*>& Bodies = Batch.GetInstanceBodies();
	for (int32 Index = 0; Index < Bodies.Num(); ++Index)
	{
		const FBodyInstance* Body = Bodies[Index];
		if (Body && Body->IsValidBodyInstance() && !Seats.Contains(Index) &&
		    FVector::DistSquared(Body->GetUnrealWorldTransform().GetLocation(), Place) < NearCm * NearCm)
		{
			StillThere.Add(Body);
		}
	}
}

void FMurimFooting::IgnoreFurniture(const FVector& TopMiddle, const FVector2D& HalfCm, double YawDeg,
                                    double OverFloorCm)
{
	constexpr double SameTopCm = 6.0; // A cover or a hollow in the seat
	const FQuat Facing = FRotator(0.0, YawDeg, 0.0).Quaternion();
	const FVector Over(0.0, 0.0, SameTopCm);
	const FVector Under(0.0, 0.0, FMath::Clamp(OverFloorCm - 1.0, 0.5, SameTopCm)); // Never down to the floor itself
	TArray<FOverlapResult> Found;
	World.OverlapMultiByChannel(Found, TopMiddle + 0.5 * (Over - Under), Facing, ECC_Pawn,
	                            FCollisionShape::MakeBox(FVector(HalfCm.X, HalfCm.Y, 0.5 * (Over + Under).Z)), Query,
	                            Response);
	// Only what carries the body: its top is at the height of the seat. A wall or a cabinet beside it is higher.
	const auto Carries = [&](const FBodyInstance* Body)
	{
		for (const FVector2D& Share : {FVector2D(0.0, 0.0), FVector2D(0.5, 0.0), FVector2D(-0.5, 0.0),
		                               FVector2D(0.0, 0.5), FVector2D(0.0, -0.5)})
		{
			const FVector At = TopMiddle + Facing.RotateVector(FVector(HalfCm.X * Share.X, HalfCm.Y * Share.Y, 0.0));
			FHitResult Top;
			if (Body && Body->IsValidBodyInstance() && Body->LineTrace(Top, At + Over, At - Under, false) &&
			    !Top.bStartPenetrating && Top.ImpactNormal.Z > 0.7)
			{
				return true;
			}
		}
		return false;
	};
	TMap<const UInstancedStaticMeshComponent*, TSet<int32>> Batches;
	for (const FOverlapResult& Each : Found)
	{
		const auto* Piece = Cast<UStaticMeshComponent>(Each.GetComponent());
		if (const auto* Batch = Cast<UInstancedStaticMeshComponent>(Piece))
		{
			const TArray<FBodyInstance*>& Bodies = Batch->GetInstanceBodies();
			if (Bodies.IsValidIndex(Each.ItemIndex) && Carries(Bodies[Each.ItemIndex]))
			{
				Batches.FindOrAdd(Batch).Add(Each.ItemIndex);
			}
		}
		else if (Piece && Carries(Piece->GetBodyInstance()))
		{
			Query.AddIgnoredComponent(Piece);
		}
	}
	for (const auto& Pair : Batches)
	{
		IgnoreInstances(*Pair.Key, Pair.Value, TopMiddle);
	}
}

bool FMurimFooting::MeetsParkedHero(const FVector& From, const FVector& To, double MarginCm) const
{
	if (ParkedRadius <= 0.0 || FMath::Min(From.Z, To.Z) >= ParkedFeet.Z + ParkedHeight + MarginCm ||
	    FMath::Max(From.Z, To.Z) + 2.0 * HalfHeightCm + MarginCm <= ParkedFeet.Z)
	{
		return false;
	}
	return FMath::PointDistToSegmentSquared(FVector(ParkedFeet.X, ParkedFeet.Y, 0.0), FVector(From.X, From.Y, 0.0),
	                                        FVector(To.X, To.Y, 0.0)) <
	       FMath::Square(ParkedRadius + RadiusCm + MarginCm);
}

bool FMurimFooting::SoleMeets(const FVector& At, double UpCm, double DownCm, double& FloorCm) const
{
	FHitResult Foot;
	if (!World.SweepSingleByChannel(Foot, At + FVector(0.0, 0.0, UpCm), At - FVector(0.0, 0.0, DownCm), FQuat::Identity,
	                                ECC_Pawn, FCollisionShape::MakeSphere(MurimFooting::SoleProbeCm), Query,
	                                Response) ||
	    Foot.bStartPenetrating || Foot.ImpactNormal.Z < 0.63 || !MurimFooting::SupportsFeet(Foot.GetComponent()))
	{
		return false;
	}
	FloorCm = Foot.Location.Z - MurimFooting::SoleProbeCm;
	// The floors of the houses are flat for collision, and their drawn boards and slabs lie up to 3 cm higher. That
	// this place carries a foot is known by now, so the rounded edge of a stone counts as well.
	constexpr double MostHigherCm = 3.0;
	FCollisionQueryParams Drawn(Query);
	Drawn.bTraceComplex = true;
	const FVector Low(At.X, At.Y, FloorCm + MurimFooting::SoleProbeCm);
	if (World.SweepSingleByChannel(Foot, Low + FVector(0.0, 0.0, MostHigherCm), Low, FQuat::Identity, ECC_Pawn,
	                               FCollisionShape::MakeSphere(MurimFooting::SoleProbeCm), Drawn, Response) &&
	    !Foot.bStartPenetrating && MurimFooting::SupportsFeet(Foot.GetComponent()))
	{
		FloorCm = Foot.Location.Z - MurimFooting::SoleProbeCm;
	}
	return true;
}

bool FMurimFooting::Contact(const FVector& At, double& FloorCm) const
{
	FHitResult Foot;
	const FVector Up(0.0, 0.0, 26.0);
	if (!World.SweepSingleByChannel(Foot, At + Up, At - Up, FQuat::Identity, ECC_Pawn,
	                                FCollisionShape::MakeSphere(3.0f), Query, Response) ||
	    Foot.bStartPenetrating || Foot.ImpactNormal.Z < 0.63 || !MurimFooting::SupportsFeet(Foot.GetComponent()))
	{
		return false;
	}
	const double Height = Foot.Location.Z - 3.0;
	if (Height < 1.0 || FMath::Abs(Height - At.Z) > StepCm)
	{
		return false;
	}
	FloorCm = Height;
	return true;
}

bool FMurimFooting::FloorAt(const FVector& At, double& FloorCm) const
{
	if (Contact(At, FloorCm))
	{
		return true;
	}
	// The middle of a sole can straddle a joint between adjacent floor sections, as at the hall's sliders.
	// Require solid, level contact on both sides within a single foot length.
	for (const FVector& Axis : {FVector::ForwardVector, FVector::RightVector})
	{
		for (const double Back : {13.0, 6.0, 20.0})
		{
			double A, B;
			if (Contact(At - Back * Axis, A) && Contact(At + (26.0 - Back) * Axis, B) && FMath::Abs(A - B) < 3.0)
			{
				FloorCm = (A + B) * 0.5;
				return true;
			}
		}
	}
	return false;
}

bool FMurimFooting::CanStand(const FVector& Feet, float MarginCm) const
{
	const auto Shape = FCollisionShape::MakeCapsule(RadiusCm + MarginCm, MurimFooting::HalfCm + MarginCm);
	for (const FBodyInstance* Body : StillThere)
	{
		if (Body->OverlapTest(Feet + MurimFooting::Centre, FQuat::Identity, Shape))
		{
			return false;
		}
	}
	return !MeetsParkedHero(Feet, Feet, MarginCm) &&
	       !World.OverlapBlockingTestByChannel(Feet + MurimFooting::Centre, FQuat::Identity, ECC_Pawn, Shape, Query,
	                                           Response);
}

bool FMurimFooting::Clear(const FVector& From, const FVector& To) const
{
	const auto Shape = FCollisionShape::MakeCapsule(RadiusCm, MurimFooting::HalfCm);
	for (const FBodyInstance* Body : StillThere)
	{
		FHitResult Hit;
		if (Body->Sweep(Hit, From + MurimFooting::Centre, To + MurimFooting::Centre, FQuat::Identity, Shape, false))
		{
			return false;
		}
	}
	return !MeetsParkedHero(From, To) &&
	       !(Doors && Doors->EntersClosingSweep(From, {To, RadiusCm, 2.0 * HalfHeightCm})) &&
	       !World.SweepTestByChannel(From + MurimFooting::Centre, To + MurimFooting::Centre, FQuat::Identity, ECC_Pawn,
	                                 Shape, Query, Response);
}

bool FMurimFooting::HandClear(const FVector& From, const FVector& To, double HalfCm) const
{
	return !World.SweepTestByChannel(From, To, FQuat::Identity, ECC_Pawn,
	                                 FCollisionShape::MakeSphere(static_cast<float>(HalfCm)), Query, Response);
}

AMurimDoorActor* FMurimFooting::OpenLeafInWay(const FVector& From, const FVector& To, double& Distance) const
{
	FHitResult Hit;
	const auto Shape = FCollisionShape::MakeCapsule(RadiusCm, MurimFooting::HalfCm);
	if (World.SweepSingleByChannel(Hit, From + MurimFooting::Centre, To + MurimFooting::Centre, FQuat::Identity,
	                               ECC_Pawn, Shape, Query, Response))
	{
		if (auto* Door = Cast<AMurimDoorActor>(Hit.GetActor()); Door && Door->GetDoorModel().IsFullyOpen())
		{
			Distance = FVector::Dist2D(From, Hit.Location);
			return Door;
		}
	}
	return nullptr;
}

bool FMurimFooting::Measure(const FVector& From, const FVector& To, TArray<FVector>* Out) const
{
	const int32 Count = FMath::Max(1, FMath::CeilToInt(FVector::Dist2D(From, To) / 5.0));
	if (Out)
	{
		Out->Reset(Count + 1);
		Out->Add(From);
	}
	FVector Feet = From;
	for (int32 I = 1; I <= Count; ++I)
	{
		FVector Next = I == Count ? To : FMath::Lerp(From, To, double(I) / Count);
		Next.Z = Feet.Z;
		const bool bSupported = FloorAt(Next, Next.Z) && (I < Count || FMath::Abs(Next.Z - To.Z) <= 3.0);
		// At a joint the supporting contact can depend on the direction of approach. End on the
		// surveyed height so the very next run starts at exactly the height it was checked from.
		if (I == Count)
		{
			Next.Z = To.Z;
		}
		// A stair or a sloping paving stone can put the head higher than a straight join predicts.
		if (!bSupported || FMath::Abs(Next.Z - Feet.Z) > StepCm || (Paths && !Paths->ClearsDressing(Feet, Next)) ||
		    !Clear(Feet, Next))
		{
			if (Out)
			{
				Out->Reset();
			}
			return false;
		}
		if (Out)
		{
			Out->Add(Next);
		}
		Feet = Next;
	}
	return true;
}
