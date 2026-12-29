#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Algo/Reverse.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/DamageType.h"
#include "GameFramework/PlayerController.h"
#include "Hero/MurimHeroAnimInstance.h"
#include "Hero/MurimHeroAnimProxy.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif
#include "Tests/MurimCityDataScope.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace
{
constexpr EAutomationTestFlags GMurimHeroWorldTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr double HeroTimeSteps[] = {1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0};
constexpr EMurimHeroGait HeroGaits[] = {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint};
constexpr double FloorZ = 200.0; // Dry ground in the city's own bounds, whose water lies at 0

void FinishHeroMoveStaticMeshCompilation(UStaticMesh* Mesh = nullptr)
{
#if WITH_EDITOR
	if (Mesh)
	{
		FStaticMeshCompilingManager::Get().FinishCompilation({Mesh});
	}
	else
	{
		FStaticMeshCompilingManager::Get().FinishAllCompilation();
	}
#else
	(void)Mesh;
#endif
}

AMurimHeroCharacter* SpawnMovementHero(UWorld* World, const FVector& Location)
{
	if (!World)
	{
		return nullptr;
	}
	const FTransform SpawnXf(FRotator::ZeroRotator, Location);
	AMurimHeroCharacter* Hero = World->SpawnActorDeferred<AMurimHeroCharacter>(
	    AMurimHeroCharacter::StaticClass(), SpawnXf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Hero)
	{
		// Movement tests verify capsule/floor/door/rescue physics without skeletal animation clip loads or pose ticks.
		if (USkeletalMeshComponent* Body = Hero->GetMesh())
		{
			Body->SetAnimInstanceClass(nullptr);
			Body->SetComponentTickEnabled(false);
		}
		Hero->FinishSpawning(SpawnXf);
	}
	return Hero;
}

FMurimHeroIntent GoYaw(double YawDeg, EMurimHeroGait Gait = EMurimHeroGait::Jog)
{
	FMurimHeroIntent Intent;
	const FVector Way = FRotator(0.0, YawDeg, 0.0).Vector();
	Intent.MoveDir = FMurimVec2{Way.X, Way.Y};
	Intent.bSprint = Gait == EMurimHeroGait::Sprint;
	Intent.bWalk = Gait == EMurimHeroGait::Walk;
	return Intent;
}

/** A small world of boxes and city pieces, ticked by the engine at a fixed step, so the real tick order is used. */
struct FHeroWorld
{
	FHeroWorld(FAutomationTestBase& InTest, double InDt) : Test(InTest), City(EMurimCityData::Crossings), Dt(InDt)
	{
		World = Scoped.World;
		World->GetWorldSettings()->NotifyBeginPlay(); // No game mode does it here
		AddBox(FVector(0.0, 0.0, FloorZ - 50.0), FVector(6000.0, 4500.0, 50.0));
		Hero = SpawnMovementHero(World, FVector(0.0, 0.0, FloorZ + 92.0));
		Hero->PlaceAt(FVector(0.0, 0.0, FloorZ), 0.0);
		// The editor holds a walking character up for the first second of a world.
		for (double Time = 0.0; Time < 1.1; Time += 0.05)
		{
			TickWorld(0.05);
		}
	}

	UBoxComponent* AddBox(const FVector& CentreCm, const FVector& HalfCm, const FRotator& Turn = FRotator::ZeroRotator)
	{
		AActor* Actor = World->SpawnActor<AActor>();
		UBoxComponent* Box = NewObject<UBoxComponent>(Actor);
		Box->SetBoxExtent(HalfCm);
		Box->SetCollisionProfileName(TEXT("BlockAll"));
		Actor->SetRootComponent(Box);
		Box->RegisterComponent();
		Actor->SetActorLocationAndRotation(CentreCm, Turn);
		return Box;
	}

	AStaticMeshActor* AddMesh(const TCHAR* GroupAndName, const FVector& AtCm, double YawDeg = 0.0)
	{
		const FString Name = FPackageName::GetShortName(GroupAndName);
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(
		    nullptr, *FString::Printf(TEXT("/Game/Shuangjin/Meshes/%s.%s"), GroupAndName, *Name));
		if (!Test.TestNotNull(FString::Printf(TEXT("%s loads"), GroupAndName), Mesh))
		{
			return nullptr;
		}
		FinishHeroMoveStaticMeshCompilation(Mesh);
		AStaticMeshActor* Actor = World->SpawnActor<AStaticMeshActor>(AtCm, FRotator(0.0, YawDeg, 0.0));
		Actor->SetMobility(EComponentMobility::Movable);
		Actor->GetStaticMeshComponent()->SetStaticMesh(Mesh);
		Actor->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		return Actor;
	}

	AMurimDoorActor* AddDoor(EMurimDoorVariant Variant, const FVector& AtCm, double YawDeg, double SpanCm, int32 Hinge)
	{
		AMurimDoorActor* Door = World->SpawnActor<AMurimDoorActor>(AtCm, FRotator::ZeroRotator);
		FMurimDoorInstanceSpec Spec;
		Spec.DoorId = TEXT("Hero_Door");
		Spec.Variant = Variant;
		Spec.LocationCm = AtCm;
		Spec.YawDeg = static_cast<float>(YawDeg);
		Spec.ClearOpeningCm = SpanCm;
		Spec.HingeSign = Hinge;
		Spec.InitialState = EMurimDoorTargetState::Closed;
		Door->InitializeFromSpec(Spec);
		return Door;
	}

	void TickWorld(double Seconds)
	{
		++GFrameCounter;
		World->Tick(ELevelTick::LEVELTICK_All, static_cast<float>(Seconds));
	}

	void Step(const FMurimHeroIntent& Intent)
	{
		const FVector Before = Hero->GetFeetCm();
		Hero->SetIntent(Intent);
		World->GetSubsystem<UMurimDoorRegistrySubsystem>()->StepAllDoors(static_cast<float>(Dt), false,
		                                                                 Hero->GetDoorBody());
		if (bUseWorldTick)
		{
			TickWorld(Dt);
		}
		else
		{
			++GFrameCounter;
			if (UMurimHeroMovementComponent* Body = Hero->GetHeroMovement())
			{
				if (Body->IsComponentTickEnabled())
				{
					Body->TickComponent(static_cast<float>(Dt), LEVELTICK_All, &Body->PrimaryComponentTick);
				}
			}
			if (Hero->IsActorTickEnabled())
			{
				Hero->Tick(static_cast<float>(Dt));
			}
		}
		MovedCm = Hero->GetFeetCm() - Before;
		SpeedCmPerSec = MovedCm.Size2D() / Dt;
	}

	void Run(const FMurimHeroIntent& Intent, double Seconds)
	{
		for (int32 Left = FMath::RoundToInt32(Seconds / Dt); Left > 0; --Left)
		{
			Step(Intent);
		}
	}

	/** The snagging rule: the longest time spent below 80% of the set speed while the condition holds. */
	template <typename TWhile>
	double LongestSlowSec(const FMurimHeroIntent& Intent, double SetSpeed, TWhile While, double LimitSec = 12.0)
	{
		double Slow = 0.0;
		double Longest = 0.0;
		bFinished = false;
		for (double Time = 0.0; Time < LimitSec; Time += Dt)
		{
			if (!While())
			{
				bFinished = true;
				break;
			}
			Step(Intent);
			Slow = SpeedCmPerSec < 0.8 * SetSpeed ? Slow + Dt : 0.0;
			SlowAt = Slow > Longest ? Feet() : SlowAt;
			Longest = FMath::Max(Longest, Slow);
		}
		return Longest;
	}

	void Place(double X, double Y, double YawDeg, double Z = FloorZ)
	{
		Hero->PlaceAt(FVector(X, Y, Z), YawDeg);
	}
	FVector Feet() const
	{
		return Hero->GetFeetCm();
	}
	const FMurimHeroMotion& Motion() const
	{
		return Hero->GetMotion();
	}
	double SetSpeed(EMurimHeroGait Gait) const
	{
		const FMurimHeroMovementConfig& C = Hero->GetHeroMovement()->GetHeroConfig();
		return Gait == EMurimHeroGait::Walk     ? C.WalkSpeedCmPerSec
		       : Gait == EMurimHeroGait::Sprint ? C.SprintSpeedCmPerSec
		                                        : C.JogSpeedCmPerSec;
	}

	FAutomationTestBase& Test;
	FMurimScopedCityData City;
	FMurimScopedTestWorld Scoped;
	UWorld* World = nullptr;
	AMurimHeroCharacter* Hero = nullptr;
	double Dt;
	FVector MovedCm = FVector::ZeroVector;
	double SpeedCmPerSec = 0.0;
	FVector SlowAt = FVector::ZeroVector;
	bool bFinished = false;
	bool bUseWorldTick = false;
};

FString Label(const TCHAR* What, double Dt, EMurimHeroGait Gait)
{
	static const TCHAR* const Names[] = {TEXT("idle"), TEXT("walk"), TEXT("jog"), TEXT("sprint")};
	return FString::Printf(TEXT("%s, %s at 1/%d s"), What, Names[static_cast<int32>(Gait)],
	                       FMath::RoundToInt32(1.0 / Dt));
}
} // namespace

// T-ENG-36: On the engine's own sweeps each gait keeps its speed, and starts, stops and reverses match the model.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroFlatGroundTest, "Murim.Runtime.Hero.T_ENG_36_FlatGround",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroFlatGroundTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	W.bUseWorldTick = true; // Verify full UWorld::Tick prerequisite ordering end-to-end.
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const EMurimHeroGait Gait : HeroGaits)
		{
			W.Place(-3000.0, 0.0, 0.0);
			const double Set = W.SetSpeed(Gait);
			W.Run(GoYaw(0.0, Gait), 0.7);
			const double From = W.Feet().X;
			W.Run(GoYaw(0.0, Gait), 2.0);
			const double Speed = (W.Feet().X - From) / 2.0;
			TestTrue(Label(*FString::Printf(TEXT("T-ENG-36 %.1f of %.1f cm/s"), Speed, Set), Dt, Gait),
			         FMath::Abs(Speed - Set) <= 0.03 * Set);
			const double StopFrom = W.Feet().X;
			W.Run(FMurimHeroIntent{}, 0.6);
			TestTrue(Label(*FString::Printf(TEXT("T-ENG-36 stands after %.1f cm"), W.Feet().X - StopFrom), Dt, Gait),
			         W.SpeedCmPerSec == 0.0 && W.Feet().X - StopFrom < 78.0);
			TestTrue(TEXT("T-ENG-36 feet on the floor"), FMath::Abs(W.Feet().Z - FloorZ) < 0.5);
		}
		W.Place(0.0, 0.0, 0.0);
		W.Run(GoYaw(0.0, EMurimHeroGait::Sprint), 1.0);
		double Reverse = 0.0;
		while (W.Motion().VelocityCmPerSec.X > -589.0 && Reverse < 2.0)
		{
			W.Step(GoYaw(180.0, EMurimHeroGait::Sprint));
			Reverse += Dt;
		}
		TestTrue(Label(*FString::Printf(TEXT("T-ENG-36 reverses in %.3f s"), Reverse), Dt, EMurimHeroGait::Sprint),
		         FMath::Abs(Reverse - 0.65) <= 0.05);
		TestTrue(TEXT("T-ENG-36 the body faces the way it goes"),
		         FMath::Abs(FMath::FindDeltaAngleDegrees(W.Hero->GetActorRotation().Yaw, W.Motion().FacingYawDeg)) <
		             0.1);
	}
	return !HasAnyErrors();
}

// T-ENG-37: Sills, kerbs and rubble up to 45 cm take no input and no halt, at three angles and off centre.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroStepsTest, "Murim.Runtime.Hero.T_ENG_37_WalksOverLowThings",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroStepsTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	const double Heights[] = {6.0, 14.0, 18.0, 30.0, 40.0, 44.5};
	for (int32 Row = 0; Row < UE_ARRAY_COUNT(Heights); ++Row)
	{
		const double Y = -2400.0 + 900.0 * Row;
		const double Half = 0.5 * Heights[Row];
		W.AddBox(FVector(0.0, Y, FloorZ + Half), FVector(12.0, 420.0, Half));    // a sill
		W.AddBox(FVector(500.0, Y, FloorZ + Half), FVector(180.0, 420.0, Half)); // a kerb up, and down again
	}
	FRandomStream Random(7);
	for (int32 Stone = 0; Stone < 60; ++Stone)
	{
		const double Half = Random.FRandRange(4.0f, 21.0f);
		W.AddBox(FVector(Random.FRandRange(-2100.0f, -1200.0f), Random.FRandRange(-200.0f, 200.0f), FloorZ + Half),
		         FVector(Random.FRandRange(8.0f, 35.0f), Random.FRandRange(8.0f, 35.0f), Half),
		         FRotator(0.0, Random.FRandRange(0.0f, 90.0f), 0.0));
	}
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		const int32 DtShift = Dt > 0.02 ? 0 : 1;
		for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(HeroGaits); ++GaitIdx)
		{
			const EMurimHeroGait Gait = HeroGaits[GaitIdx];
			const double Set = W.SetSpeed(Gait);
			for (int32 Row = 0; Row < UE_ARRAY_COUNT(Heights); ++Row)
			{
				const bool bBoundaryHeight = Row == 0 || Row == 2 || Row == 5; // 6.0, 18.0, 44.5 cm
				if (!bCanonicalDt && !bBoundaryHeight)
				{
					continue;
				}
				const int32 BoundaryIdx = Row == 0 ? 0 : (Row == 2 ? 1 : 2);
				if (!bCanonicalDt && GaitIdx != (BoundaryIdx + DtShift) % UE_ARRAY_COUNT(HeroGaits))
				{
					continue;
				}
				const double Y = -2400.0 + 900.0 * Row;
				for (const double Angle : {0.0, 30.0, 60.0})
				{
					if (!bCanonicalDt && Angle == 30.0)
					{
						continue;
					}
					if (Dt < 0.01 && Gait == EMurimHeroGait::Walk && Angle == 0.0)
					{
						continue;
					}
					if (bCanonicalDt)
					{
						if (Angle == 0.0 && GaitIdx != (Row == 0 ? 0 : (Row % 2 == 1 ? 1 : 2)))
						{
							continue;
						}
						if (Angle != 0.0)
						{
							const double PreferredAngle = ((Row + GaitIdx) % 2 == 0) ? 30.0 : 60.0;
							if (Angle != PreferredAngle)
							{
								continue;
							}
						}
					}
					for (const double Side : {-1.0, 1.0})
					{
						const double PreferredSide =
						    bCanonicalDt ? (((Row + GaitIdx + (Angle > 0.0 ? 1 : 0)) % 2 == 0) ? 1.0 : -1.0)
						                 : (Dt > 0.02 ? -1.0 : 1.0);
						if (Side != PreferredSide)
						{
							continue;
						}
						// Down again at the far edge of the kerb is part of each crossing.
						const double Run = Angle == 0.0 ? 820.0 : 90.0;
						const double Drift = FMath::Tan(FMath::DegreesToRadians(Angle));
						W.Place(-320.0, Y + Side * 60.0 - 320.0 * Drift, Angle);
						double Highest = 0.0;
						double BodyJump = 0.0;
						FString JumpAt;
						W.Run(GoYaw(Angle, Gait), 0.4);
						double BodyZ = W.Hero->GetMesh()->GetComponentLocation().Z;
						const double Slow = W.LongestSlowSec(
						    GoYaw(Angle, Gait), Set,
						    [&]()
						    {
							    const double Z = W.Hero->GetMesh()->GetComponentLocation().Z;
							    Highest = FMath::Max(Highest, W.Feet().Z - FloorZ);
							    if (FMath::Abs(Z - BodyZ) > BodyJump)
							    {
								    BodyJump = FMath::Abs(Z - BodyZ);
								    const FFindFloorResult& Floor = W.Hero->GetHeroMovement()->CurrentFloor;
								    JumpAt = FString::Printf(TEXT("at X %.1f, feet moved %.2f, body off feet %.2f, "
								                                  "grounded %d, stairs %d, contact %.3f, face %.3f"),
								                             W.Feet().X, W.MovedCm.Z,
								                             W.Hero->GetHeroMovement()->GetVisualOffsetCm(),
								                             W.Motion().bGrounded, W.Motion().bStairs,
								                             Floor.HitResult.Normal.Z, Floor.HitResult.ImpactNormal.Z);
							    }
							    BodyZ = Z;
							    return W.Feet().X < Run;
						    },
						    16.0);
						const FString Case = Label(
						    *FString::Printf(TEXT("T-ENG-37 %.0f cm at %.0f deg"), Heights[Row], Angle), Dt, Gait);
						TestTrue(Case + FString::Printf(TEXT(": gets over, at %.0f of %.0f"), W.Feet().X, Run),
						         W.bFinished);
						TestTrue(Case + FString::Printf(TEXT(": %.3f s below 80%%"), Slow), Slow <= 0.1 + 1.0e-6);
						TestTrue(Case + FString::Printf(TEXT(": body moved %.2f cm in a frame, %s"), BodyJump, *JumpAt),
						         BodyJump <= Heights[Row] * (1.0 - FMath::Exp(-Dt / 0.07)) + 2.0);
						TestTrue(Case + TEXT(": went over the top"), Highest > Heights[Row] - 1.0);
					}
				}
			}
			for (const double Y : {-60.0, 0.0, 60.0})
			{
				const double CanonicalY = GaitIdx == 0 ? -60.0 : (GaitIdx == 1 ? 0.0 : 60.0);
				if (bCanonicalDt && Y != CanonicalY)
				{
					continue;
				}
				if (!bCanonicalDt &&
				    (Y != 0.0 || (Dt > 0.02 ? Gait != EMurimHeroGait::Jog : Gait != EMurimHeroGait::Sprint)))
				{
					continue;
				}
				W.Place(-2350.0, Y, 0.0);
				W.Run(GoYaw(0.0, Gait), 0.4);
				const double Slow =
				    W.LongestSlowSec(GoYaw(0.0, Gait), Set, [&]() { return W.Feet().X < -1100.0; }, 20.0);
				TestTrue(Label(*FString::Printf(TEXT("T-ENG-37 rubble at %.0f: %.3f s below 80%%, up to %s"), Y, Slow,
				                                *W.SlowAt.ToCompactString()),
				               Dt, Gait),
				         W.bFinished && Slow <= 0.1 + 1.0e-6);
			}
		}
	}
	return !HasAnyErrors();
}

// T-ENG-38: Two seconds against a stool, chest or low table never lifts the hero onto it. The hero walks past it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroFurnitureTest, "Murim.Runtime.Hero.T_ENG_38_SteersRoundFurniture",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroFurnitureTest::RunTest(const FString& Parameters)
{
	const TCHAR* const Pieces[] = {TEXT("Furniture/SM_Stool_Square"), TEXT("Furniture/SM_Chest_Small"),
	                               TEXT("Furniture/SM_Table_Low"),    TEXT("Furniture/SM_Bench_Long"),
	                               TEXT("Trade/SM_Basket_Fish"),      TEXT("Trade/SM_TeaChest_Nested"),
	                               TEXT("Street/SM_Pallet_Freight"),  TEXT("Trade/SM_Sack_Full")};
	const double Sides[] = {-25.0, 0.0, 10.0, 40.0};
	FHeroWorld W(*this, HeroTimeSteps[0]);
	for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Pieces); ++Idx)
	{
		W.AddMesh(Pieces[Idx], FVector(0.0, -2400.0 + 650.0 * Idx, FloorZ), 0.0);
	}
	// A chest with a wall beside it and too little room between. The shorter side is a pocket, so she takes the other.
	W.AddMesh(TEXT("Trade/SM_TeaChest_Full"), FVector(0.0, 3300.0, FloorZ), 0.0);
	W.AddBox(FVector(0.0, 3385.0, FloorZ + 150.0), FVector(200.0, 10.0, 150.0));
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		const int32 DtShift = Dt > 0.02 ? 0 : 1;
		for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Pieces); ++Idx)
		{
			const double Y = -2400.0 + 650.0 * Idx;
			const bool bBoundaryPiece = Idx == 0 || Idx == 2 || Idx == 6;
			if (!bCanonicalDt && !bBoundaryPiece)
			{
				continue;
			}
			for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(HeroGaits); ++GaitIdx)
			{
				const EMurimHeroGait Gait = HeroGaits[GaitIdx];
				if (bCanonicalDt)
				{
					if (GaitIdx != Idx % UE_ARRAY_COUNT(HeroGaits) && !(Idx == 0 && GaitIdx == 1))
					{
						continue;
					}
				}
				else
				{
					if (Dt < 0.01 && Gait == EMurimHeroGait::Walk)
					{
						continue;
					}
					const int32 TargetGait = Dt > 0.02 ? (Idx % UE_ARRAY_COUNT(HeroGaits)) : (Idx == 2 ? 1 : 2);
					if (GaitIdx != TargetGait)
					{
						continue;
					}
				}
				const double Side = Sides[(Idx + GaitIdx + (bCanonicalDt ? 0 : DtShift + 1)) % UE_ARRAY_COUNT(Sides)];
				{
					W.Place(-320.0, Y + Side, 0.0);
					double Highest = 0.0;
					double Slow = 0.0;
					double LongestSlow = 0.0;
					W.Run(GoYaw(0.0, Gait), 0.4);
					const double Seconds = FMath::Max(2.0, 480.0 / W.SetSpeed(Gait));
					for (double Time = 0.0; Time < Seconds; Time += Dt)
					{
						W.Step(GoYaw(0.0, Gait));
						Highest = FMath::Max(Highest, W.Feet().Z - FloorZ);
						Slow = W.SpeedCmPerSec < 0.5 * W.SetSpeed(Gait) ? Slow + Dt : 0.0;
						LongestSlow = FMath::Max(LongestSlow, Slow);
					}
					const FString Case =
					    Label(*FString::Printf(TEXT("T-ENG-38 %s from %.0f"), Pieces[Idx], Side), Dt, Gait);
					TestTrue(Case + FString::Printf(TEXT(": lifted %.1f cm"), Highest), Highest < 2.0);
					TestTrue(Case + FString::Printf(TEXT(": past it, at %.0f"), W.Feet().X), W.Feet().X > 90.0);
					TestTrue(Case + FString::Printf(TEXT(": %.2f s below half speed"), LongestSlow),
					         LongestSlow <= 0.2);

					// Looking at a place just behind the piece swings the wanted way round. She still passes it on one
					// side.
					const FVector Goal(200.0, Y, FloorZ);
					W.Place(-260.0, Y + Side, 0.0);
					bool bPivoted = false;
					double Time = 0.0;
					const double Limit = 2.0 + 700.0 / W.SetSpeed(Gait);
					for (; Time < Limit && W.Feet().X < Goal.X && FVector::Dist2D(W.Feet(), Goal) > 40.0; Time += Dt)
					{
						const FVector Way = Goal - W.Feet();
						W.Step(GoYaw(FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X)), Gait));
						bPivoted |= W.Motion().Phase == EMurimHeroPhase::Pivot;
					}
					TestTrue(
					    Case + FString::Printf(TEXT(": to a place behind it, now at %s"), *W.Feet().ToCompactString()),
					    Time < Limit && !bPivoted);
				}
			}
		}

		for (const EMurimHeroGait Gait : HeroGaits)
		{
			if (!bCanonicalDt && (Dt > 0.02 ? Gait != EMurimHeroGait::Jog : Gait != EMurimHeroGait::Sprint))
			{
				continue;
			}
			// 520 cm ahead and about 17 cm for the way round. At a sprint that is half the 0.38 s start and 537 cm at
			// 590 cm/s, so 1.10 s. The 1.52 s given here leave no room for trying the pocket first, and the speed says
			// so too.
			W.Place(-420.0, 3310.0, 0.0);
			W.Run(GoYaw(0.0, Gait), 0.4);
			double IntoPocket = 0.0;
			const double Seconds = 0.1 + 600.0 / W.SetSpeed(Gait);
			double Time = 0.0;
			const double Slow = W.LongestSlowSec(
			    GoYaw(0.0, Gait), W.SetSpeed(Gait),
			    [&]()
			    {
				    Time += Dt;
				    IntoPocket = FMath::Max(IntoPocket, W.Feet().Y - 3310.0);
				    return W.Feet().X < 100.0;
			    },
			    Seconds);
			const FString Case = Label(*FString::Printf(TEXT("T-ENG-38 past a pocket, at %s after %.2f s"),
			                                            *W.Feet().ToCompactString(), 0.4 + Time),
			                           Dt, Gait);
			AddInfo(Case + FString::Printf(TEXT(", %.3f s below 80%%, %.1f cm toward the pocket"), Slow, IntoPocket));
			TestTrue(Case + TEXT(": gets past on the open side"), W.bFinished && W.Feet().Y < 3300.0);
			TestTrue(Case + FString::Printf(TEXT(": %.3f s below 80%%"), Slow), Slow <= 0.1 + 1.0e-6);
			TestTrue(Case + FString::Printf(TEXT(": %.1f cm toward the pocket"), IntoPocket), IntoPocket < 1.0);
		}
	}
	return !HasAnyErrors();
}

// T-ENG-48: What stops her body is what her feet, knees, hands and face look out for. Where she stands at a wall or a
// shut door, the look ahead has to find it as near as her body does.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSeesWallsTest, "Murim.Runtime.HeroLegs.SeesWhatStopsHerBody",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroSeesWallsTest::RunTest(const FString& Parameters)
{
	constexpr double BodyCm = 34.0;
	constexpr double BallCm = 6.0;
	constexpr double AheadCm = 300.0;
	FHeroWorld W(*this, HeroTimeSteps[0]);
	W.AddBox(FVector(AheadCm, -1800.0, FloorZ + 100.0), FVector(10.0, 100.0, 100.0));
	W.AddMesh(TEXT("Street/SM_Lamp_Post"), FVector(AheadCm, -1200.0, FloorZ));
	W.AddMesh(TEXT("Furniture/SM_Cabinet_Tall"), FVector(AheadCm, -600.0, FloorZ));
	W.AddDoor(EMurimDoorVariant::SingleHinged, FVector(AheadCm, 520.0, FloorZ), 90.0, 160.0, 1);
	const auto ClearCm = [&W](const FVector& AtCm)
	{
		const FVector From = AtCm + FVector(0.0, 0.0, 60.0);
		return FMurimHeroWorldFloor(W.World, W.Hero, false).ClearLength(From, From + FVector(200.0, 0.0, 0.0), BallCm);
	};
	const TPair<const TCHAR*, double> Lanes[] = {{TEXT("a wall"), -1800.0}, {TEXT("a shut door"), 600.0}};
	for (const TPair<const TCHAR*, double>& Lane : Lanes)
	{
		// She pulls up in front of it by herself, so only a jump brings her body right against it.
		W.Place(0.0, Lane.Value, 0.0);
		W.Run(GoYaw(0.0), 1.5);
		const double Short = ClearCm(W.Feet());
		TestTrue(FString::Printf(TEXT("%s: she pulls up %.1f cm short of it"), Lane.Key, Short - BodyCm),
		         Short > BodyCm && Short < BodyCm + 25.0);
		FMurimHeroIntent Jump = GoYaw(0.0);
		Jump.bJumpPressed = true;
		W.Step(Jump);
		W.Run(GoYaw(0.0), 1.2);
		const double Clear = ClearCm(W.Feet());
		const FString Said = FString::Printf(
		    TEXT("%s stops her after %.0f cm, and it is clear for %.1f cm ahead of her"), Lane.Key, W.Feet().X, Clear);
		AddInfo(Said);
		TestTrue(Said, W.Feet().X < AheadCm && FMath::Abs(Clear - BodyCm) < 3.0);
	}
	// She finds her way round a slim piece, but sees it as she comes.
	for (const TPair<const TCHAR*, double>& Lane : {TPair<const TCHAR*, double>(TEXT("a lamp post"), -1200.0),
	                                                TPair<const TCHAR*, double>(TEXT("a cabinet"), -600.0)})
	{
		const double Clear = ClearCm(FVector(AheadCm - 100.0, Lane.Value, FloorZ));
		const FString Said = FString::Printf(TEXT("%s a metre ahead: it is clear for %.1f cm"), Lane.Key, Clear);
		AddInfo(Said);
		TestTrue(Said, Clear > 40.0 && Clear < 100.0);
	}
	TestTrue(TEXT("On open ground nothing is in the way"), ClearCm(FVector(0.0, 1800.0, FloorZ)) > 199.9);
	// A look that begins inside something says nothing about what is ahead of her.
	TestTrue(TEXT("From inside a wall nothing is in the way"), ClearCm(FVector(AheadCm, -1800.0, FloorZ)) > 199.9);
	return !HasAnyErrors();
}

// T-ENG-38: Falling, jumping or being put onto furniture ends on real floor within half a second of touching it, and
// the hero never hangs. The hero in the city once stayed in the air above a stand for good.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroOffFurnitureTest, "Murim.Runtime.Hero.T_ENG_38_NeverStaysOnFurniture",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroOffFurnitureTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	const TCHAR* const Pieces[] = {TEXT("Furniture/SM_Stool_Square"), TEXT("Furniture/SM_Chest_Small"),
	                               TEXT("Furniture/SM_Table_Low"), TEXT("Furniture/SM_Bench_Long")};
	for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Pieces); ++Idx)
	{
		W.AddMesh(Pieces[Idx], FVector(0.0, -2400.0 + 600.0 * Idx, FloorZ));
	}
	// Two crates with a gap too narrow for a body, and four round a hole with no way out on foot.
	W.AddMesh(TEXT("Trade/SM_TeaChest_Full"), FVector(0.0, 545.0, FloorZ));
	W.AddMesh(TEXT("Trade/SM_TeaChest_Full"), FVector(0.0, 655.0, FloorZ));
	for (const FVector2D& Side :
	     {FVector2D(57.0, 0.0), FVector2D(-57.0, 0.0), FVector2D(0.0, 50.0), FVector2D(0.0, -50.0)})
	{
		W.AddMesh(TEXT("Trade/SM_TeaChest_Full"), FVector(Side.X, 1200.0 + Side.Y, FloorZ));
	}
	W.AddMesh(TEXT("Furniture/SM_Cabinet_Tall"), FVector(-3000.0, 0.0, FloorZ));

	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);

		const auto OnFloor = [&]()
		{ return W.Hero->GetHeroMovement()->IsMovingOnGround() && FMath::Abs(W.Feet().Z - FloorZ) < 1.0; };
		// Runs until the hero has touched something and stands on the floor again, then watches for another two
		// seconds.
		const auto ComesDown = [&](const FString& Case, const FMurimHeroIntent& Intent)
		{
			double TouchedSec = -1.0;
			double DownSec = -1.0;
			double Time = 0.0;
			double LastZ = W.Feet().Z;
			for (; Time < 3.0 && DownSec < 0.0; Time += Dt)
			{
				W.Step(Intent);
				const bool bStopped =
				    W.Hero->GetHeroMovement()->IsLeavingPiece() ||
				    (W.Feet().Z < LastZ + 0.5 && W.MovedCm.Z > -60.0 * Dt && !W.Motion().bJumpStarted &&
				     W.Motion().Phase == EMurimHeroPhase::Fall && Time > 0.15);
				LastZ = W.Feet().Z;
				TouchedSec = TouchedSec < 0.0 && bStopped ? Time : TouchedSec;
				DownSec = OnFloor() ? Time : DownSec;
			}
			const double Taken = DownSec - (TouchedSec < 0.0 ? DownSec : TouchedSec);
			TestTrue(Case + FString::Printf(TEXT(": ends at %s"), *W.Feet().ToCompactString()), DownSec >= 0.0);
			AddInfo(Case + FString::Printf(TEXT(": touches at %.3f s, on the floor %.3f s later at %s"), TouchedSec,
			                               Taken, *W.Feet().ToCompactString()));
			TestTrue(Case + FString::Printf(TEXT(": on the floor %.2f s after touching"), Taken),
			         DownSec >= 0.0 && Taken <= 0.5 + Dt);
			W.Run(FMurimHeroIntent{}, 0.15);
			bool bStays = true;
			for (double Rest = 0.0; Rest < 0.35; Rest += Dt)
			{
				W.Step(FMurimHeroIntent{});
				bStays &= OnFloor();
			}
			TestTrue(Case + TEXT(": stays down"), bStays);
			const FVector From = W.Feet();
			W.Run(GoYaw(0.0), 0.35);
			TestTrue(Case + TEXT(": under control"), FVector::Dist2D(W.Feet(), From) > 60.0);
			TestEqual(Case + TEXT(": without a rescue"), W.Hero->GetRescueCount(), 0);
		};
		const auto Drop = [&](const FString& Case, const FVector2D& At, const FMurimHeroIntent& Intent)
		{
			W.Place(-1500.0, 0.0, 0.0);
			W.Hero->SetActorLocation(FVector(At, FloorZ + 180.0 + 92.15));
			W.Hero->GetHeroMovement()->SetMovementMode(MOVE_Falling);
			ComesDown(Case, Intent);
		};
		for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(Pieces); ++Idx)
		{
			const double Y = -2400.0 + 600.0 * Idx;
			const bool bDropPiece = bCanonicalDt || (Dt > 0.02 ? Idx == 0 : Idx == 2);
			if (bDropPiece)
			{
				for (const FVector2D& Aside : {FVector2D(0.0, 0.0), FVector2D(14.0, 6.0), FVector2D(0.0, 30.0)})
				{
					if (!bCanonicalDt && Aside.Y > 0.0)
					{
						continue;
					}
					if (bCanonicalDt && Aside.Y > 20.0 && Idx % 2 != 0)
					{
						continue;
					}
					const FString Case = Label(*FString::Printf(TEXT("T-ENG-38 dropped on %s, %.0f %.0f aside"),
					                                            Pieces[Idx], Aside.X, Aside.Y),
					                           Dt, EMurimHeroGait::Idle);
					Drop(Case, FVector2D(0.0, Y) + Aside, FMurimHeroIntent{});
				}
				if ((bCanonicalDt && Idx % 2 == 0) || !bCanonicalDt)
				{
					FMurimHeroIntent Walk;
					Walk.bWalk = true;
					Drop(Label(*FString::Printf(TEXT("T-ENG-38 dropped on %s with the walk toggle"), Pieces[Idx]), Dt,
					           EMurimHeroGait::Walk),
					     FVector2D(0.0, Y), Walk);
				}
			}

			W.Place(0.0, Y, 0.0);
			TestTrue(Label(*FString::Printf(TEXT("T-ENG-38 put on %s, stands beside it at %s"), Pieces[Idx],
			                                *W.Feet().ToCompactString()),
			               Dt, EMurimHeroGait::Idle),
			         FMath::Abs(W.Feet().Z - FloorZ) < 0.5 && FVector::Dist2D(W.Feet(), FVector(0.0, Y, 0.0)) < 160.0);
			W.Run(FMurimHeroIntent{}, 0.35);
			TestTrue(TEXT("T-ENG-38 and stays there"), OnFloor());
		}
		if (bCanonicalDt || Dt > 0.02)
		{
			Drop(Label(TEXT("T-ENG-38 dropped between two crates"), Dt, EMurimHeroGait::Idle), FVector2D(0.0, 600.0),
			     FMurimHeroIntent{});
		}
		if (bCanonicalDt || Dt < 0.01)
		{
			Drop(Label(TEXT("T-ENG-38 dropped among four crates"), Dt, EMurimHeroGait::Idle), FVector2D(0.0, 1200.0),
			     FMurimHeroIntent{});
		}

		// A jump onto the low table from the side, carried on, let go and held back.
		const TArray<FMurimHeroIntent> JumpIntents =
		    bCanonicalDt ? TArray<FMurimHeroIntent>{GoYaw(90.0), FMurimHeroIntent{}, GoYaw(-90.0)}
		                 : TArray<FMurimHeroIntent>{Dt > 0.02 ? GoYaw(90.0) : FMurimHeroIntent{}};
		for (const FMurimHeroIntent& Then : JumpIntents)
		{
			W.Place(0.0, -1200.0 - 230.0, 90.0);
			FMurimHeroIntent Press = GoYaw(90.0);
			W.Run(Press, 0.25);
			Press.bJumpPressed = true;
			W.Step(Press);
			double Highest = 0.0;
			for (double Time = 0.0; Time < 0.3; Time += Dt)
			{
				W.Step(GoYaw(90.0));
				Highest = FMath::Max(Highest, W.Feet().Z - FloorZ);
			}
			TestTrue(TEXT("T-ENG-38 the jump is high enough to matter"), Highest > 45.0);
			ComesDown(Label(TEXT("T-ENG-38 jumped onto a low table"), Dt, EMurimHeroGait::Jog), Then);
		}

		// A jump on the spot, in the open, hangs at the top and is no fall that has got stuck.
		W.Place(-4000.0, 0.0, 0.0);
		FMurimHeroIntent OnTheSpot;
		OnTheSpot.bJumpPressed = true;
		W.Step(OnTheSpot);
		bool bLeftSpot = false;
		for (double Time = 0.0; Time < 0.9; Time += Dt)
		{
			W.Step(FMurimHeroIntent{});
			bLeftSpot |= W.Hero->GetHeroMovement()->IsLeavingPiece();
		}
		TestTrue(TEXT("T-ENG-38 a jump on the spot comes down on the spot"),
		         !bLeftSpot && OnFloor() && FVector::Dist2D(W.Feet(), FVector(-4000.0, 0.0, 0.0)) < 1.0);

		// A jump held against the side of a tall cabinet hangs for a moment too, and is only a jump.
		W.Place(-3090.0, 0.0, 0.0);
		FMurimHeroIntent Push = GoYaw(0.0);
		Push.bJumpPressed = true;
		W.Step(Push);
		bool bHopped = false;
		double Farthest = 0.0;
		const FVector UpFrom = W.Feet();
		for (double Time = 0.0; Time < 0.6; Time += Dt)
		{
			W.Step(GoYaw(0.0));
			bHopped |= W.Hero->GetHeroMovement()->IsLeavingPiece();
			Farthest = FMath::Max(Farthest, FVector::Dist2D(W.Feet(), UpFrom));
		}
		TestTrue(Label(*FString::Printf(TEXT("T-ENG-38 a jump against a cabinet strays %.1f cm"), Farthest), Dt,
		               EMurimHeroGait::Jog),
		         !bHopped && Farthest < 6.0);
	}
	return !HasAnyErrors();
}

// T-ENG-39: Up and down a flight at each gait: within 10% of the set stair speed, on the ground, never stuck. The
// visible treads of the city's own stairs count where their collision is one slope. A ramp is not a stair.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroFlightsTest, "Murim.Runtime.Hero.T_ENG_39_StairsAndRamps",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroFlightsTest::RunTest(const FString& Parameters)
{
	struct FFlight
	{
		const TCHAR* Name;
		FVector2D Foot; // Centre of the first riser
		double UpYawDeg;
		double TreadCm, RiseCm;
		int32 Rises;
	};
	FHeroWorld W(*this, HeroTimeSteps[0]);
	for (int32 Tread = 0; Tread < 16; ++Tread)
	{
		const double Top = 17.9 * (Tread + 1);
		const double Half = Tread == 15 ? 300.0 : 14.75;
		W.AddBox(FVector(29.5 * Tread + Half, -2000.0, FloorZ + 0.5 * Top), FVector(Half, 150.0, 0.5 * Top));
	}
	// Real pieces: treads as collision, and an indoor timber flight with one slope under 25 treads of 27 cm.
	W.AddMesh(TEXT("Landmarks/SM_CanalWarehouse_Interior"), FVector(0.0, 1000.0, FloorZ));
	for (const double Slope : {6.0, 15.0, 30.0})
	{
		const double Y = Slope * 60.0 - 1500.0;
		W.AddBox(FVector(-3000.0, Y, FloorZ), FVector(400.0, 100.0, 5.0), FRotator(Slope, 0.0, 0.0));
	}
	const FFlight Flights[] = {{TEXT("stone"), FVector2D(0.0, -2000.0), 0.0, 29.5, 17.9, 16},
	                           {TEXT("warehouse"), FVector2D(-1060.0, 1290.0), -90.0, 27.0, 17.6, 25}};
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		for (int32 FlightIdx = 0; FlightIdx < UE_ARRAY_COUNT(Flights); ++FlightIdx)
		{
			const FFlight& Flight = Flights[FlightIdx];
			const FVector2D Up(FRotator(0.0, Flight.UpYawDeg, 0.0).Vector());
			const double Run = Flight.TreadCm * (Flight.Rises - 1);
			for (const EMurimHeroGait Gait : HeroGaits)
			{
				const FMurimHeroMovementConfig& C = W.Hero->GetHeroMovement()->GetHeroConfig();
				const double Set =
				    Flight.TreadCm * (Gait == EMurimHeroGait::Walk ? C.StairWalkTreadsPerStep * C.StairWalkStepsPerSec
				                      : Gait == EMurimHeroGait::Jog
				                          ? C.StairJogTreadsPerStep * C.StairJogStepsPerSec
				                          : C.StairSprintTreadsPerStep * C.StairSprintStepsPerSec);
				for (const bool bUp : {true, false})
				{
					// At 60 Hz, cover all 6 (Walk/Jog/Sprint x up/down) on the indoor warehouse flight (AC-006)
					// plus orthogonal coverage on the open-air flight and 30/120 Hz timesteps.
					const bool bRun = bCanonicalDt
					                      ? ((FlightIdx == 0 &&
					                          ((Gait == EMurimHeroGait::Walk && bUp) || Gait == EMurimHeroGait::Jog ||
					                           (Gait == EMurimHeroGait::Sprint && !bUp))) ||
					                         FlightIdx == 1)
					                      : (Dt > 0.02 ? ((FlightIdx == 0 && Gait == EMurimHeroGait::Jog && bUp) ||
					                                      (FlightIdx == 1 && Gait == EMurimHeroGait::Sprint && !bUp))
					                                   : ((FlightIdx == 0 && Gait == EMurimHeroGait::Sprint && !bUp) ||
					                                      (FlightIdx == 1 && Gait == EMurimHeroGait::Jog && bUp)));
					if (!bRun)
					{
						continue;
					}
					const FVector2D From = Flight.Foot + Up * (bUp ? -60.0 : Run + 60.0);
					const double Yaw = Flight.UpYawDeg + (bUp ? 0.0 : 180.0);
					W.Place(From.X, From.Y, Yaw, FloorZ + (bUp ? 0.0 : Flight.RiseCm * Flight.Rises));
					double Time = 0.0;
					double Inside = 0.0;
					double InsideSec = 0.0;
					double WorstLine = 0.0;
					double AirSec = 0.0;
					bool bRightWay = true;
					const auto Along = [&]() { return (FVector2D(W.Feet()) - Flight.Foot) | Up; };
					while (Time < 14.0 && (bUp ? Along() < Run + 40.0 : Along() > -40.0))
					{
						W.Step(GoYaw(Yaw, Gait));
						Time += Dt;
						AirSec += W.Motion().bGrounded ? 0.0 : Dt;
						const double Now = Along();
						const double Entered = bUp ? Now : Run - Now;
						if (Entered > FMath::Min(150.0, 0.45 * Run) && Entered < Run - 60.0)
						{
							Inside += W.SpeedCmPerSec * Dt;
							InsideSec += Dt;
							bRightWay &= W.Motion().bStairs && (W.Motion().RiseCm > 0.0) == bUp;
							const double Line = FloorZ + Flight.RiseCm * (Now / Flight.TreadCm + 0.5);
							const double BodyZ = W.Hero->GetMesh()->GetComponentLocation().Z;
							WorstLine = FMath::Max(WorstLine, FMath::Abs(BodyZ - Line));
						}
					}
					const double Speed = Inside / FMath::Max(InsideSec, 1.0e-6);
					const FString Case =
					    Label(*FString::Printf(TEXT("T-ENG-39 %s %s"), Flight.Name, bUp ? TEXT("up") : TEXT("down")),
					          Dt, Gait);
					AddInfo(Case + FString::Printf(TEXT(": %.1f of %.1f cm/s, body within %.1f cm of the slope"), Speed,
					                               Set, WorstLine));
					TestTrue(Case + TEXT(": arrives"), Time < 14.0);
					TestTrue(Case + FString::Printf(TEXT(": %.1f of %.1f cm/s"), Speed, Set),
					         FMath::Abs(Speed - Set) <= 0.1 * Set);
					TestTrue(Case + TEXT(": reads the flight all the way"), InsideSec > 0.0 && bRightWay);
					TestTrue(Case + FString::Printf(TEXT(": %.3f s in the air"), AirSec), AirSec == 0.0);
					TestTrue(Case + FString::Printf(TEXT(": body %.1f cm off the slope"), WorstLine), WorstLine <= 6.0);
				}
			}
		}
		for (const double Slope : {6.0, 15.0, 30.0})
		{
			if (!bCanonicalDt && (Dt > 0.02 ? Slope != 15.0 : Slope != 30.0))
			{
				continue;
			}
			const double Y = Slope * 60.0 - 1500.0;
			W.Place(-3000.0, Y, 0.0, FloorZ + 5.0 / FMath::Cos(FMath::DegreesToRadians(Slope)));
			bool bStairs = false;
			const double Slow = W.LongestSlowSec(GoYaw(0.0), 380.0,
			                                     [&]()
			                                     {
				                                     bStairs |= W.Motion().bStairs;
				                                     return W.Feet().X < -2720.0;
			                                     });
			TestFalse(FString::Printf(TEXT("T-ENG-39 a ramp of %.0f deg is not a stair"), Slope), bStairs);
			TestTrue(FString::Printf(TEXT("T-ENG-39 ramp of %.0f deg: %.2f s slow with the start"), Slope, Slow),
			         Slow <= 0.25);
			TestTrue(TEXT("T-ENG-39 climbs the ramp"),
			         W.bFinished && W.Feet().Z > FloorZ + 0.9 * 280.0 * FMath::Tan(FMath::DegreesToRadians(Slope)));
		}
	}
	return !HasAnyErrors();
}

// T-ENG-39: On a flight the drawn body goes along the even slope through its treads, from half a tread before the first
// riser to half a tread after the last. Up to there and from there on she is drawn on the ground, however early she
// reads the flight. She was up to 29 cm inside the landing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroDrawnBodyTest, "Murim.Runtime.Hero.T_ENG_39_DrawnBodyAtAFlight",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroDrawnBodyTest::RunTest(const FString& Parameters)
{
	struct FFlight
	{
		const TCHAR* Name;
		double Y, TreadCm, RiseCm;
		int32 Rises;
	};
	const FFlight Flights[] = {{TEXT("steepest"), -2500.0, 26.0, 17.9, 14},
	                           {TEXT("median"), 0.0, 32.0, 17.8, 12},
	                           {TEXT("porch"), 2500.0, 31.0, 15.0, 3}};
	constexpr double RunUpCm = 350.0;
	FHeroWorld W(*this, HeroTimeSteps[0]);
	for (const FFlight& Flight : Flights)
	{
		for (int32 Tread = 0; Tread < Flight.Rises; ++Tread)
		{
			const double Half = 0.5 * (Tread == Flight.Rises - 1 ? RunUpCm + 500.0 : Flight.TreadCm);
			const double High = 0.5 * Flight.RiseCm * (Tread + 1);
			W.AddBox(FVector(Flight.TreadCm * Tread + Half, Flight.Y, FloorZ + High), FVector(Half, 400.0, High));
		}
	}
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		for (int32 FlightIdx = 0; FlightIdx < UE_ARRAY_COUNT(Flights); ++FlightIdx)
		{
			const FFlight& Flight = Flights[FlightIdx];
			const double Run = Flight.TreadCm * (Flight.Rises - 1);
			const double Top = Flight.RiseCm * Flight.Rises;
			const auto LineAt = [&Flight, Top](double X)
			{ return FMath::Clamp(Flight.RiseCm * (X / Flight.TreadCm + 0.5), 0.0, Top); };
			for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(HeroGaits); ++GaitIdx)
			{
				const EMurimHeroGait Gait = HeroGaits[GaitIdx];
				const int32 DtShift = Dt > 0.02 ? 0 : 1;
				if (!bCanonicalDt)
				{
					// At 120 fps run Walk on the short porch flight and Jog/Sprint on the longer flights.
					const int32 TargetGait = Dt > 0.02 ? (FlightIdx % UE_ARRAY_COUNT(HeroGaits))
					                                   : (FlightIdx == 2 ? 0 : (FlightIdx == 0 ? 1 : 2));
					if (GaitIdx != TargetGait)
					{
						continue;
					}
				}
				else if (Gait == EMurimHeroGait::Walk && FlightIdx == 0)
				{
					continue;
				}
				for (const bool bUp : {true, false})
				{
					const bool bPreferredUp =
					    bCanonicalDt ? ((FlightIdx + GaitIdx) % 2 == 0) : ((FlightIdx + DtShift + 1) % 2 == 0);
					if (bUp != bPreferredUp)
					{
						continue;
					}
					const double Yaw = bUp ? 0.0 : 180.0;
					W.Place(bUp ? -RunUpCm : Run + RunUpCm, Flight.Y, Yaw, FloorZ + (bUp ? 0.0 : Top));
					double LevelOff = 0.0;
					double LineOff = 0.0;
					double Hop = 0.0;
					double WorstX = 0.0;
					double LastOff = 0.0;
					bool bThere = false;
					for (double Time = 0.0; Time < 20.0 && !bThere; Time += Dt)
					{
						W.Step(GoYaw(Yaw, Gait));
						const double X = W.Feet().X;
						const double Body = W.Feet().Z + W.Hero->GetHeroMovement()->GetVisualOffsetCm() - FloorZ;
						const double Off = Body - LineAt(X);
						bThere = bUp ? X > Run + 200.0 : X < -200.0;
						if (bUp ? X > -200.0 : X < Run + 200.0)
						{
							const bool bLevel = X < -0.5 * Flight.TreadCm || X > Run + 0.5 * Flight.TreadCm;
							double& Most = bLevel ? LevelOff : LineOff;
							WorstX = bLevel && FMath::Abs(Off) > Most ? X : WorstX;
							Most = FMath::Max(Most, FMath::Abs(Off));
							Hop = FMath::Max(Hop, FMath::Abs(Off - LastOff));
						}
						LastOff = Off;
					}
					const FString Case = Label(*FString::Printf(TEXT("T-ENG-39 drawn on the %s flight, %s"),
					                                            Flight.Name, bUp ? TEXT("up") : TEXT("down")),
					                           Dt, Gait);
					AddInfo(Case +
					        FString::Printf(TEXT(": %.1f cm off the ground beside it at %.0f, %.1f cm off its slope, "
					                             "%.2f cm a frame against them"),
					                        LevelOff, WorstX, LineOff, Hop));
					TestTrue(Case + TEXT(": arrives"), bThere);
					TestTrue(Case + FString::Printf(TEXT(": %.1f cm off the ground at %.0f"), LevelOff, WorstX),
					         LevelOff <= 3.0);
					TestTrue(Case + FString::Printf(TEXT(": %.1f cm off the slope"), LineOff), LineOff <= 2.0);
					TestTrue(Case + FString::Printf(TEXT(": %.2f cm in a frame"), Hop),
					         Hop <= 1.5 * FMath::Max(1.0, 60.0 * Dt));
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-ENG-39: A jump is 55 cm and 0.67 s within 5% in the world too, a press just after an edge counts, and a fall of
// 10 m ends standing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroWorldJumpTest, "Murim.Runtime.Hero.T_ENG_39_JumpEdgeAndFall",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroWorldJumpTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	W.AddBox(FVector(0.0, 1500.0, FloorZ + 500.0), FVector(300.0, 300.0, 500.0));
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		FMurimHeroIntent Press = GoYaw(0.0);
		Press.bJumpPressed = true;
		W.Place(-2000.0, 0.0, 0.0);
		W.Run(GoYaw(0.0), 0.5);
		double Top = 0.0;
		double Air = 0.0;
		W.Step(Press);
		TestTrue(TEXT("T-ENG-39 jumps on the press"), W.Motion().bJumpStarted);
		for (; !W.Hero->GetHeroMovement()->IsMovingOnGround() && Air < 2.0; Air += Dt)
		{
			Top = FMath::Max(Top, W.Feet().Z - FloorZ);
			W.Step(GoYaw(0.0));
			TestEqual(TEXT("T-ENG-39 the motion knows the landing in its own frame"), W.Motion().bGrounded,
			          W.Hero->GetHeroMovement()->IsMovingOnGround());
		}
		Air += Dt;
		AddInfo(
		    Label(*FString::Printf(TEXT("T-ENG-39 jump of %.2f cm and %.3f s"), Top, Air), Dt, EMurimHeroGait::Jog));
		TestTrue(Label(*FString::Printf(TEXT("T-ENG-39 top %.1f cm"), Top), Dt, EMurimHeroGait::Jog),
		         FMath::Abs(Top - 55.0) <= 0.05 * 55.0);
		TestTrue(Label(*FString::Printf(TEXT("T-ENG-39 %.3f s in the air"), Air), Dt, EMurimHeroGait::Jog),
		         FMath::Abs(Air - 0.67) <= 0.05 * 0.67 + 1.0e-6);

		W.Place(0.0, 1500.0, 0.0, FloorZ + 1000.0);
		double AfterEdge = 0.0;
		while (AfterEdge < 0.08 - 1.0e-6)
		{
			W.Step(GoYaw(0.0));
			AfterEdge += W.Hero->GetHeroMovement()->IsMovingOnGround() ? 0.0 : Dt;
		}
		W.Step(Press);
		TestTrue(Label(TEXT("T-ENG-39 a late press at the edge jumps"), Dt, EMurimHeroGait::Jog),
		         W.Motion().bJumpStarted);
		W.Run(GoYaw(0.0), 2.5);
		TestTrue(TEXT("T-ENG-39 lands alive from 10 m and runs on"),
		         IsValid(W.Hero) && FMath::Abs(W.Feet().Z - FloorZ) < 0.5 && W.SpeedCmPerSec > 370.0);
		AddInfo(
		    Label(*FString::Printf(TEXT("T-ENG-39 fall of 10 m: down at %.0f cm/s after %.3f s, runs on at %.0f cm/s"),
		                           W.Motion().LandSpeedCmPerSec, W.Motion().AirTimeSec, W.SpeedCmPerSec),
		          Dt, EMurimHeroGait::Jog));
		TestTrue(FString::Printf(TEXT("T-ENG-39 hit the ground at %.0f cm/s"), W.Motion().LandSpeedCmPerSec),
		         W.Motion().LandSpeedCmPerSec > 1300.0 && W.Motion().LandSpeedCmPerSec < 1600.0);
	}
	return !HasAnyErrors();
}

// T-ENG-39: Off an edge at a jog and a sprint. The engine's own MaxWalkSpeed is 0, so this shows that nothing in it
// slows, stops or turns the hero on the way from walking to falling to walking. 44 cm is a step down, 50 cm and more is
// a fall, at every time step.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroEdgeRunTest, "Murim.Runtime.Hero.T_ENG_39_OffAnEdgeAtARun",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroEdgeRunTest::RunTest(const FString& Parameters)
{
	constexpr double Drops[] = {44.0, 50.0, 60.0, 200.0};
	constexpr EMurimHeroGait Gaits[] = {EMurimHeroGait::Jog, EMurimHeroGait::Sprint};
	constexpr double EdgeX = -500.0;
	double Landed[UE_ARRAY_COUNT(Drops)][UE_ARRAY_COUNT(Gaits)][UE_ARRAY_COUNT(HeroTimeSteps)] = {};
	FHeroWorld W(*this, HeroTimeSteps[0]);
	for (int32 Row = 0; Row < UE_ARRAY_COUNT(Drops); ++Row)
	{
		const double Drop = Drops[Row];
		const double Y = -3000.0 + 1500.0 * Row;
		W.AddBox(FVector(EdgeX - 1000.0, Y, FloorZ + 0.5 * Drop), FVector(1000.0, 400.0, 0.5 * Drop));
	}
	for (int32 Pace = 0; Pace < UE_ARRAY_COUNT(HeroTimeSteps); ++Pace)
	{
		const double Dt = HeroTimeSteps[Pace];
		W.Dt = Dt;
		const double Gravity = 8.0 * 55.0 / (0.67 * 0.67);
		for (int32 Row = 0; Row < UE_ARRAY_COUNT(Drops); ++Row)
		{
			const double Drop = Drops[Row];
			const double Y = -3000.0 + 1500.0 * Row;
			for (int32 Which = 0; Which < UE_ARRAY_COUNT(Gaits); ++Which)
			{
				const EMurimHeroGait Gait = Gaits[Which];
				const double Set = W.SetSpeed(Gait);
				W.Place(EdgeX - 420.0, Y, 0.0, FloorZ + Drop);
				double AirSec = 0.0;
				double SpeedOff = 0.0;
				double ModelOff = 0.0;
				double Aside = 0.0;
				double Beyond = 0.0;
				double Slowest = 1.0e6;
				double FirstSpeed = -1.0;
				double LeftX = 0.0;
				double SinceLanding = -1.0;
				for (double Time = 0.0; Time < 5.0 && W.Feet().X < EdgeX + 800.0 && SinceLanding < 0.3; Time += Dt)
				{
					const bool bWasInAir = !W.Hero->GetHeroMovement()->IsMovingOnGround();
					const double BodyZ = W.Hero->GetMesh()->GetComponentLocation().Z;
					const double FallBefore = FMath::Abs(W.Hero->GetHeroMovement()->Velocity.Z);
					W.Step(GoYaw(0.0, Gait));
					const bool bInAir = !W.Hero->GetHeroMovement()->IsMovingOnGround();
					Aside = FMath::Max(Aside, FMath::Abs(W.Feet().Y - Y));
					if (bInAir && AirSec == 0.0)
					{
						FirstSpeed = W.SpeedCmPerSec;
						LeftX = W.Feet().X - EdgeX;
					}
					if (bInAir || bWasInAir)
					{
						SpeedOff = FMath::Max(SpeedOff, FMath::Abs(W.SpeedCmPerSec - Set));
						ModelOff = FMath::Max(ModelOff, FMath::Abs(W.SpeedCmPerSec - W.Motion().SpeedCmPerSec));
					}
					AirSec += bInAir ? Dt : 0.0;
					if (bWasInAir && !bInAir)
					{
						Landed[Row][Which][Pace] = W.Feet().X - EdgeX;
						SinceLanding = 0.0;
					}
					SinceLanding += SinceLanding >= 0.0 ? Dt : 0.0;
					if (W.Feet().X > EdgeX - 60.0)
					{
						const double Fall = FMath::Max(FallBefore, FMath::Abs(W.Hero->GetHeroMovement()->Velocity.Z)) +
						                    (bWasInAir ? Gravity * Dt : 0.0);
						const double Moved = FMath::Abs(W.Hero->GetMesh()->GetComponentLocation().Z - BodyZ);
						Beyond = FMath::Max(Beyond, Moved - Fall * Dt);
						Slowest = FMath::Min(Slowest, W.SpeedCmPerSec);
					}
				}
				const FString Case = Label(*FString::Printf(TEXT("T-ENG-39 off %.0f cm"), Drop), Dt, Gait);
				AddInfo(Case + FString::Printf(
				                   TEXT(": lets go %.1f cm past the edge at %.1f cm/s, %.3f s in the air, down at %.1f "
				                        "cm, slowest %.1f cm/s, %.2f cm aside, body %.2f cm a frame beyond its fall"),
				                   LeftX, FirstSpeed, AirSec, Landed[Row][Which][Pace], Slowest, Aside, Beyond));
				TestTrue(Case + FString::Printf(TEXT(": %.2f cm aside"), Aside), Aside < 0.5);
				TestTrue(Case + FString::Printf(TEXT(": never slower than %.1f"), Slowest), Slowest >= 0.97 * Set);
				TestEqual(Case + TEXT(": keeps the gait"), static_cast<int32>(W.Motion().Gait),
				          static_cast<int32>(Gait));
				if (Drop < 45.0)
				{
					TestTrue(Case + FString::Printf(TEXT(": a step, not a fall, %.3f s"), AirSec), AirSec == 0.0);
					continue;
				}
				// Free fall, less up to 7 cm that the rounded base sinks before it lets go of the rim, on whole frames.
				const double Fall = FMath::Sqrt(2.0 * Drop / Gravity);
				const double SunkFall = FMath::Sqrt(2.0 * (Drop - 9.0) / Gravity);
				TestTrue(Case + FString::Printf(TEXT(": first falling frame at %.1f"), FirstSpeed),
				         FMath::Abs(FirstSpeed - Set) <= 0.01 * Set);
				TestTrue(Case + FString::Printf(TEXT(": %.2f cm/s off the gait"), SpeedOff), SpeedOff <= 0.01 * Set);
				TestTrue(Case + FString::Printf(TEXT(": %.2f cm/s off the model"), ModelOff), ModelOff <= 0.01 * Set);
				TestTrue(Case + FString::Printf(TEXT(": %.3f s for %.3f"), AirSec, Fall),
				         AirSec > SunkFall - Dt - 1.0e-6 && AirSec < Fall + Dt + 1.0e-6);
				TestTrue(Case + FString::Printf(TEXT(": body %.2f cm a frame beyond its fall"), Beyond), Beyond <= 3.0);
				TestTrue(Case + TEXT(": lands and runs on"),
				         SinceLanding >= 0.3 && FMath::Abs(W.Feet().Z - FloorZ) < 0.5);
			}
		}
	}
	for (int32 Row = 1; Row < UE_ARRAY_COUNT(Drops); ++Row)
	{
		for (int32 Which = 0; Which < UE_ARRAY_COUNT(Gaits); ++Which)
		{
			// Letting go of the edge and coming down are each noticed up to one frame late, so 1/30 s may be two of its
			// own frames of travel further on. Nothing else may add to that.
			const double(&At)[UE_ARRAY_COUNT(HeroTimeSteps)] = Landed[Row][Which];
			const double Apart = FMath::Max3(At[0], At[1], At[2]) - FMath::Min3(At[0], At[1], At[2]);
			const double Allowed = 2.0 * (Which == 0 ? 380.0 : 590.0) / 30.0;
			TestTrue(FString::Printf(TEXT("T-ENG-39 off %.0f cm the landings are %.1f cm apart, %.1f allowed"),
			                         Drops[Row], Apart, Allowed),
			         Apart <= Allowed);
		}
	}
	return !HasAnyErrors();
}

namespace
{
struct FLedgeRest
{
	double PastCm = 0.0;
	double FeetZ = 0.0;
	double FastestCmPerSec = 0.0; // Once the stop is over
	double LateCm = 0.0;          // What still moves in the last half second
	bool bStands = false;
};

/** Run up to full steady gait speed, then no key for 1.5 s. */
FLedgeRest RunAndStop(FHeroWorld& W, const FVector& FromCm, double YawDeg, EMurimHeroGait Gait)
{
	FLedgeRest Rest;
	W.Place(FromCm.X, FromCm.Y, YawDeg, FromCm.Z);
	W.Run(GoYaw(YawDeg, Gait), 0.55);
	bool bStopped = false;
	for (double Time = 0.0; Time < 1.5; Time += W.Dt)
	{
		W.Step(FMurimHeroIntent{});
		Rest.FastestCmPerSec = bStopped ? FMath::Max(Rest.FastestCmPerSec, W.SpeedCmPerSec) : 0.0;
		Rest.LateCm += Time > 1.2 ? W.MovedCm.Size() : 0.0;
		bStopped |= W.Motion().SpeedCmPerSec < 1.0;
	}
	Rest.FeetZ = W.Feet().Z;
	Rest.bStands = W.Hero->GetHeroMovement()->IsMovingOnGround();
	return Rest;
}

/** The whole way she goes in 1.6 s without a key. */
double WayAtRest(FHeroWorld& W)
{
	double WayCm = 0.0;
	for (double Time = 0.0; Time < 1.6; Time += W.Dt)
	{
		W.Step(FMurimHeroIntent{});
		WayCm += W.MovedCm.Size2D();
	}
	return WayCm;
}
} // namespace

// T-ENG-39: The rounded base of the body would rest with its middle up to 33 cm out over a drop. She comes to rest on
// the ledge or below it, with her weight over her feet: at most 1 cm past an edge that is deeper than a step, and 4 cm
// inside it after a step back. The limits here leave half a centimetre for the floor.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLedgeRestTest, "Murim.Runtime.Hero.T_ENG_39_RestsOnTheLedge",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroLedgeRestTest::RunTest(const FString& Parameters)
{
	constexpr double Drops[] = {18.0, 25.0, 45.0, 90.0};
	constexpr double Edge = 0.0;
	const TPair<double, double> Stops[] = {{0.0, -6.0}, {0.0, 3.0}, {0.0, 8.0}, {0.0, 14.0}, {0.0, 21.0}, {50.0, 17.0}};
	FHeroWorld W(*this, HeroTimeSteps[0]);
	for (int32 Row = 0; Row < UE_ARRAY_COUNT(Drops); ++Row)
	{
		W.AddBox(FVector(Edge - 1000.0, -2700.0 + 1800.0 * Row, FloorZ + 0.5 * Drops[Row]),
		         FVector(1000.0, 850.0, 0.5 * Drops[Row]));
	}
	for (int32 Tread = 0; Tread < 8; ++Tread)
	{
		W.AddBox(FVector(3000.0 + 28.0 * Tread + 11.5, 3000.0, FloorZ + 100.0 + 17.2 * Tread),
		         FVector(11.5, 150.0, 5.0));
	}
	W.AddBox(FVector(4400.0, 0.0, FloorZ + 8.5), FVector(100.0, 300.0, 8.5));
	W.AddBox(FVector(4370.0, 0.0, FloorZ + 24.5), FVector(100.0, 300.0, 24.5));
	W.AddBox(FVector(4400.0, 2000.0, FloorZ + 75.0), FVector(100.0, 300.0, 75.0));
	W.AddBox(FVector(4620.0, 2000.0, FloorZ + 60.0), FVector(100.0, 300.0, 60.0));
	const FRotator Turn(-20.0, 0.0, 0.0);
	const FVector Top(-3500.0, 0.0, FloorZ + 260.0);
	W.AddBox(Top - Turn.RotateVector(FVector(300.0, 0.0, 100.0)), FVector(300.0, 300.0, 100.0), Turn);

	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		const int32 DtShift = Dt > 0.02 ? 0 : 1;
		for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(HeroGaits); ++GaitIdx)
		{
			const EMurimHeroGait Gait = HeroGaits[GaitIdx];
			if (Dt < 0.01 && Gait == EMurimHeroGait::Walk)
			{
				continue;
			}
			// The whole way of such a run on level ground, so that each start ends where it should.
			RunAndStop(W, FVector(2000.0, 0.0, FloorZ), 0.0, Gait);
			const double WayCm = W.Feet().X - 2000.0;
			for (int32 Row = 0; Row < UE_ARRAY_COUNT(Drops); ++Row)
			{
				const double Drop = Drops[Row];
				if (!bCanonicalDt)
				{
					const int32 TargetGait =
					    Dt > 0.02 ? ((Row + DtShift) % UE_ARRAY_COUNT(HeroGaits)) : (Row % 2 == 0 ? 1 : 2);
					if (GaitIdx != TargetGait)
					{
						continue;
					}
				}
				for (int32 StopIdx = 0; StopIdx < UE_ARRAY_COUNT(Stops); ++StopIdx)
				{
					const int32 TargetStop = bCanonicalDt
					                             ? ((Row * 2 + GaitIdx) % UE_ARRAY_COUNT(Stops))
					                             : ((Row * 2 + (DtShift == 0 ? 1 : 4)) % UE_ARRAY_COUNT(Stops));
					if (StopIdx != TargetStop)
					{
						continue;
					}
					const TPair<double, double>& Stop = Stops[StopIdx];
					const FVector End(Edge + Stop.Value, -2700.0 + 1800.0 * Row, FloorZ + Drop);
					FLedgeRest Rest =
					    RunAndStop(W, End - FRotator(0.0, Stop.Key, 0.0).Vector() * WayCm, Stop.Key, Gait);
					Rest.PastCm = W.Feet().X - Edge;
					const FString Case =
					    Label(*FString::Printf(TEXT("T-ENG-39 stops %.0f cm past an edge of %.0f cm at %.0f deg"),
					                           Stop.Value, Drop, Stop.Key),
					          Dt, Gait);
					AddInfo(
					    Case +
					    FString::Printf(
					        TEXT(": rests %.1f cm past it, feet %.1f above the ground, at most %.1f cm/s on the way"),
					        Rest.PastCm, Rest.FeetZ - FloorZ, Rest.FastestCmPerSec));
					const bool bBelow = Rest.FeetZ < FloorZ + 1.0;
					TestTrue(Case + TEXT(": stands"), Rest.bStands && (bBelow || Rest.FeetZ > FloorZ + Drop - 12.0));
					TestTrue(Case + FString::Printf(TEXT(": still moves %.2f cm"), Rest.LateCm), Rest.LateCm < 0.1);
					TestTrue(Case + FString::Printf(TEXT(": slides at %.1f cm/s"), Rest.FastestCmPerSec),
					         Rest.FastestCmPerSec <= 60.0);
					if (Drop < 20.0) // A step. Her feet reach the ground below it, so she stays where she stopped
					{
						TestTrue(Case + FString::Printf(TEXT(": moved to %.1f"), Rest.PastCm),
						         FMath::Abs(Rest.PastCm - Stop.Value) < 1.0);
						continue;
					}
					TestTrue(Case + FString::Printf(TEXT(": rests %.1f cm out"), Rest.PastCm),
					         bBelow || Rest.PastCm <= 1.5);
					TestTrue(Case + TEXT(": no further back than needed"),
					         Rest.PastCm > FMath::Min(Stop.Value, -4.0) - 1.0);
				}
			}
			// With a key she goes where the player says. Along the edge, that is along the edge.
			W.Place(Edge + 14.0, 2700.0, 90.0, FloorZ + 90.0);
			W.Run(GoYaw(90.0, Gait), 0.5);
			TestTrue(Label(*FString::Printf(TEXT("T-ENG-39 nothing pulls against a key, at %.1f"), W.Feet().X - Edge),
			               Dt, Gait),
			         FMath::Abs(W.Feet().X - Edge - 14.0) < 1.0 && W.Feet().Y > 2730.0);
		}
		// On a flight with open slits before its risers, like the one at the east quay, she stands where she stopped.
		const double OpenStepCm = bCanonicalDt ? 27.0 : 54.0;
		for (double Along = 60.0; Along < 150.0; Along += OpenStepCm)
		{
			W.Place(3000.0 + Along, 3000.0, 180.0, FloorZ + 105.0 + 17.2 * FMath::FloorToDouble((Along + 20.0) / 28.0));
			W.Run(FMurimHeroIntent{}, 0.2);
			const FVector Then = W.Feet();
			W.Run(FMurimHeroIntent{}, 0.7);
			TestTrue(FString::Printf(TEXT("T-ENG-39 stands still on an open flight, at %.0f, %.0f fps: %.1f cm"), Along,
			                         1.0 / Dt, FVector::Dist2D(Then, W.Feet())),
			         W.Hero->GetHeroMovement()->IsMovingOnGround() && FVector::Dist2D(Then, W.Feet()) < 0.5);
		}
		// Beside a low step she stays, though the edge of a plinth lies behind it. She climbs nothing by herself.
		for (const double Past : {4.5, 5.0, 5.5})
		{
			if (!bCanonicalDt && Past != 5.0)
			{
				continue;
			}
			W.Place(4500.0 + Past, 0.0, 0.0, FloorZ + 17.0);
			const double WayCm = WayAtRest(W);
			TestTrue(
			    FString::Printf(TEXT("T-ENG-39 %.1f cm past a step with a plinth behind it at %.0f fps: goes %.1f cm, "
			                         "to %.1f above the ground"),
			                    Past, 1.0 / Dt, WayCm, W.Feet().Z - FloorZ),
			    WayCm < 0.5 && W.Feet().Z < FloorZ + 18.0);
		}
		// Over a gap she goes back to the ledge that holds her, and never by way of the lower one across from it.
		for (const double Past : {4.0, 11.0, 15.0})
		{
			if (!bCanonicalDt && Past != 11.0)
			{
				continue;
			}
			W.Place(4500.0 + Past, 2000.0, 0.0, FloorZ + 150.0);
			const double WayCm = WayAtRest(W);
			TestTrue(FString::Printf(TEXT("T-ENG-39 %.0f cm out over a gap at %.0f fps: goes %.1f cm, to %.1f"), Past,
			                         1.0 / Dt, WayCm, W.Feet().X - 4500.0),
			         WayCm < Past + 6.0 && W.Feet().X < 4501.5 && W.Feet().Z > FloorZ + 145.0);
		}
		// A quay that slopes 20 degrees down to its edge. The body touches such ground 12 cm to one side.
		for (const double Past : {8.0, 14.0, 20.0})
		{
			if (!bCanonicalDt && Past != 14.0)
			{
				continue;
			}
			W.Place(Top.X + Past, Top.Y, 0.0, Top.Z);
			W.Run(FMurimHeroIntent{}, 1.4);
			const FVector Then = W.Feet();
			W.Run(FMurimHeroIntent{}, 0.4);
			const double Rests = W.Feet().X - Top.X;
			const FString Case =
			    FString::Printf(TEXT("T-ENG-39 %.0f cm past the edge of a slope at %.0f fps"), Past, 1.0 / Dt);
			TestTrue(Case + FString::Printf(TEXT(": rests at %.1f"), Rests),
			         W.Feet().Z < FloorZ + 1.0 || (Rests <= 1.5 && Rests > -7.0));
			TestTrue(Case + TEXT(": stands still"),
			         W.Hero->GetHeroMovement()->IsMovingOnGround() && FVector::Dist(Then, W.Feet()) < 0.1);
		}
	}
	return !HasAnyErrors();
}

// T-ENG-39: Drift in a jump at a run, with the key let go, held, and turned 90 degrees. docs/movement-baseline.md says:
// "Jump, if in scope | About 0.55 m high and 0.67 s in the air. Accept a press up to 0.15 s before landing and 0.10 s
// after leaving an edge. No landing lockout". The steering in the air is AirControlCmPerSec2 in HeroMovement.json, 5
// m/s2. The path is worked out here by hand from those numbers, not taken from the model.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAirDriftTest, "Murim.Runtime.Hero.T_ENG_39_DriftInAJump",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroAirDriftTest::RunTest(const FString& Parameters)
{
	enum
	{
		LetGo,
		Held,
		Turned,
		Ways
	};
	const TCHAR* const Names[Ways] = {TEXT("let go"), TEXT("held"), TEXT("turned 90 deg")};
	constexpr EMurimHeroGait Gaits[] = {EMurimHeroGait::Jog, EMurimHeroGait::Sprint};
	constexpr double StraightSec = 1.0 / 30.0; // The key changes at the same moment for every time step
	constexpr double CompareSec = 0.6;
	FVector Compared[UE_ARRAY_COUNT(Gaits)][Ways][UE_ARRAY_COUNT(HeroTimeSteps)];
	FHeroWorld W(*this, HeroTimeSteps[0]);
	for (int32 Pace = 0; Pace < UE_ARRAY_COUNT(HeroTimeSteps); ++Pace)
	{
		const double Dt = HeroTimeSteps[Pace];
		W.Dt = Dt;
		const FMurimHeroMovementConfig& C = W.Hero->GetHeroMovement()->GetHeroConfig();
		const double Up = 4.0 * C.JumpHeightCm / C.JumpAirTimeSec;
		const double Gravity = 2.0 * Up / C.JumpAirTimeSec;
		for (int32 Which = 0; Which < UE_ARRAY_COUNT(Gaits); ++Which)
		{
			const EMurimHeroGait Gait = Gaits[Which];
			const double Set = W.SetSpeed(Gait);
			for (int32 Way = 0; Way < Ways; ++Way)
			{
				const FMurimHeroIntent Then =
				    Way == LetGo ? FMurimHeroIntent{} : GoYaw(Way == Turned ? 90.0 : 0.0, Gait);
				FMurimHeroIntent Press = GoYaw(0.0, Gait);
				W.Place(-2500.0, 0.0, 0.0);
				W.Run(Press, 0.6);
				const FVector From = W.Feet();
				Press.bJumpPressed = true;
				W.Step(Press);
				TestTrue(TEXT("T-ENG-39 jumps on the press"), W.Motion().bJumpStarted);
				double Time = Dt;
				for (; Time < StraightSec - 1.0e-6; Time += Dt)
				{
					W.Step(GoYaw(0.0, Gait));
				}
				double SpeedOff = 0.0;
				double PlaceOff = 0.0;
				double HeightOff = 0.0;
				while (Time < 2.0)
				{
					W.Step(Then);
					Time += Dt;
					if (W.Hero->GetHeroMovement()->IsMovingOnGround())
					{
						break;
					}
					// Turned, the velocity moves in a straight line from (Set, 0) toward (0, Set) at the steering rate.
					const double Push = Way == Turned ? C.AirControlCmPerSec2 * UE_DOUBLE_INV_SQRT_2 : 0.0;
					const double Steered = Time - StraightSec;
					const FVector2D Velocity(Set - Push * Steered, Push * Steered);
					const double Bend = 0.5 * Push * Steered * Steered;
					const FVector2D Place(Set * Time - Bend, Bend);
					const FVector Moved = W.Feet() - From;
					const FMurimVec2& Now = W.Motion().VelocityCmPerSec;
					SpeedOff = FMath::Max(SpeedOff, FVector2D::Distance(FVector2D(Now.X, Now.Y), Velocity));
					PlaceOff = FMath::Max(PlaceOff, FVector2D::Distance(FVector2D(Moved), Place));
					HeightOff = FMath::Max(HeightOff, FMath::Abs(Moved.Z - (Up * Time - 0.5 * Gravity * Time * Time)));
					if (FMath::IsNearlyEqual(Time, CompareSec, 1.0e-6))
					{
						Compared[Which][Way][Pace] = Moved;
					}
				}
				const FString Case = Label(*FString::Printf(TEXT("T-ENG-39 jump, key %s"), Names[Way]), Dt, Gait);
				const FVector At = Compared[Which][Way][Pace];
				AddInfo(Case +
				        FString::Printf(TEXT(": down after %.3f s, at 0.6 s %.2f ahead, %.2f aside, %.2f up. Off the "
				                             "sum by %.2f cm/s, %.3f cm on the ground, %.3f cm in height"),
				                        Time, At.X, At.Y, At.Z, SpeedOff, PlaceOff, HeightOff));
				TestTrue(Case + FString::Printf(TEXT(": %.2f cm/s off"), SpeedOff), SpeedOff <= 3.0);
				TestTrue(Case + FString::Printf(TEXT(": %.3f cm off its path"), PlaceOff), PlaceOff <= 1.0);
				TestTrue(Case + FString::Printf(TEXT(": %.3f cm off its height"), HeightOff), HeightOff <= 1.0);
				TestTrue(Case + FString::Printf(TEXT(": %.3f s in the air"), Time),
				         FMath::Abs(Time - 0.67) <= 0.05 * 0.67 + 1.0e-6);
				W.Run(Then, 1.0);
				const double Wanted = Way == LetGo ? 0.0 : Set;
				const double Yaw = Way == Turned ? 90.0 : 0.0;
				TestTrue(Case + FString::Printf(TEXT(": afterwards %.0f cm/s, facing %.0f"), W.SpeedCmPerSec,
				                                W.Motion().FacingYawDeg),
				         FMath::Abs(W.SpeedCmPerSec - Wanted) <= 0.03 * Set &&
				             FMath::Abs(W.Motion().FacingYawDeg - Yaw) < 1.0);
			}
		}
	}
	for (int32 Which = 0; Which < UE_ARRAY_COUNT(Gaits); ++Which)
	{
		for (int32 Way = 0; Way < Ways; ++Way)
		{
			// The model's distances are closed sums, equal at any step. What is left is the engine's contact gap of
			// about 0.1 cm a sweep, so 1 cm is generous and still a twentieth of one frame of sprinting.
			const FVector* const At = Compared[Which][Way];
			const double Apart =
			    FMath::Max3(FVector::Dist(At[0], At[1]), FVector::Dist(At[1], At[2]), FVector::Dist(At[0], At[2]));
			TestTrue(
			    FString::Printf(TEXT("T-ENG-39 jump, key %s: %.3f cm apart between the time steps"), Names[Way], Apart),
			    Apart <= 1.0);
		}
	}
	return !HasAnyErrors();
}

// T-ENG-40: E at a run opens the door in time. An opening leaf passes through the hero and a closing one waits.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroDoorsTest, "Murim.Runtime.Hero.T_ENG_40_DoorsAtARun",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroDoorsTest::RunTest(const FString& Parameters)
{
	const EMurimDoorVariant Variants[] = {EMurimDoorVariant::SingleHinged, EMurimDoorVariant::DoubleHinged,
	                                      EMurimDoorVariant::SlidingLattice, EMurimDoorVariant::CourtyardGate};
	FHeroWorld W(*this, HeroTimeSteps[0]);
	// A wall across the way with a 1.6 m opening. The leaf runs along Y, so the hero meets it square on.
	W.AddBox(FVector(0.0, -580.0, FloorZ + 150.0), FVector(10.0, 500.0, 150.0));
	W.AddBox(FVector(0.0, 580.0, FloorZ + 150.0), FVector(10.0, 500.0, 150.0));
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		for (int32 VarIdx = 0; VarIdx < UE_ARRAY_COUNT(Variants); ++VarIdx)
		{
			const EMurimDoorVariant Variant = Variants[VarIdx];
			if (!bCanonicalDt &&
			    (Dt > 0.02
			         ? (Variant != EMurimDoorVariant::SingleHinged && Variant != EMurimDoorVariant::SlidingLattice)
			         : (Variant != EMurimDoorVariant::DoubleHinged && Variant != EMurimDoorVariant::CourtyardGate)))
			{
				continue;
			}
			for (const int32 Hinge : {1, -1})
			{
				if (!bCanonicalDt && ((Dt > 0.02 && Hinge < 0) || (Dt < 0.01 && Hinge > 0)))
				{
					continue;
				}
				if (bCanonicalDt && Variant != EMurimDoorVariant::SingleHinged && Hinge != ((VarIdx % 2 == 0) ? 1 : -1))
				{
					continue;
				}
				const bool bSliding = Variant == EMurimDoorVariant::SlidingLattice;
				AMurimDoorActor* Door =
				    W.AddDoor(Variant, FVector(0.0, bSliding ? 0.0 : -80.0, FloorZ), 90.0, 160.0, Hinge);
				const auto Name = [&](const TCHAR* What, EMurimHeroGait Gait)
				{
					return Label(*FString::Printf(TEXT("T-ENG-40 door %d hinge %d %s"), static_cast<int32>(Variant),
					                              Hinge, What),
					             Dt, Gait);
				};

				W.Place(-300.0, 0.0, 0.0);
				W.Run(GoYaw(0.0), 1.1);
				TestTrue(Name(TEXT("shut, it stops the hero"), EMurimHeroGait::Jog),
				         W.Feet().X < -30.0 && W.Feet().X > -60.0);
				TestTrue(Name(TEXT("is offered"), EMurimHeroGait::Jog),
				         W.Hero->GetDoorTargetInfo().bHasTarget && W.Hero->GetTargetDoorActor() == Door);

				for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(HeroGaits); ++GaitIdx)
				{
					const EMurimHeroGait Gait = HeroGaits[GaitIdx];
					if (bCanonicalDt)
					{
						const int32 TargetGait = (Variant == EMurimDoorVariant::SingleHinged && Hinge > 0) ? 0
						                         : (Variant == EMurimDoorVariant::SingleHinged ||
						                            Variant == EMurimDoorVariant::SlidingLattice)
						                             ? 1
						                             : 2;
						if (GaitIdx != TargetGait)
						{
							continue;
						}
					}
					else if (Dt > 0.02 ? Gait != EMurimHeroGait::Jog : Gait != EMurimHeroGait::Sprint)
					{
						continue;
					}
					Door->ResetDoorToClosed();
					W.Place(Gait == EMurimHeroGait::Walk ? -500.0 : -750.0, 0.0, 0.0);
					bool bPressed = false;
					double PressedAt = 0.0;
					W.Run(GoYaw(0.0, Gait), 0.4);
					const double Slow = W.LongestSlowSec(GoYaw(0.0, Gait), W.SetSpeed(Gait),
					                                     [&]()
					                                     {
						                                     if (!bPressed && W.Hero->GetDoorTargetInfo().bHasTarget)
						                                     {
							                                     PressedAt = W.Feet().X;
							                                     bPressed = W.Hero->InteractWithDoor();
						                                     }
						                                     return W.Feet().X < 250.0;
					                                     });
					TestTrue(
					    Name(*FString::Printf(TEXT("pressed at %.0f cm, %.3f s below 80%%"), -PressedAt, Slow), Gait),
					    bPressed && W.bFinished && Slow <= 0.1 + 1.0e-6);
					TestTrue(Name(TEXT("within reach"), Gait), -PressedAt >= 300.0);
				}

				// Open onto a hero who stands in the leaf's way. Nothing moves the hero and the hero can walk off.
				for (const double X : {-70.0, 70.0})
				{
					if ((!bCanonicalDt || Variant != EMurimDoorVariant::SingleHinged) &&
					    X != (Hinge > 0 ? -70.0 : 70.0))
					{
						continue;
					}
					Door->ResetDoorToClosed();
					W.Place(X, 0.0, 0.0);
					const FVector Stood = W.Feet();
					Door->ToggleDoor();
					W.Run(FMurimHeroIntent{}, 0.85);
					TestTrue(Name(TEXT("opens"), EMurimHeroGait::Idle), Door->GetDoorModel().IsFullyOpen());
					TestTrue(Name(TEXT("never shoves"), EMurimHeroGait::Idle), FVector::Dist(W.Feet(), Stood) < 0.5);
					W.Run(GoYaw(X > 0.0 ? 0.0 : 180.0), 0.65);
					TestTrue(Name(TEXT("never traps"), EMurimHeroGait::Jog), FMath::Abs(W.Feet().X) > 200.0);
				}

				// Close it on a hero in the doorway, who then leaves.
				W.Place(0.0, 0.0, 0.0);
				Door->ToggleDoor();
				W.Run(FMurimHeroIntent{}, 0.9);
				TestTrue(Name(TEXT("a closing leaf waits"), EMurimHeroGait::Idle),
				         Door->GetDoorModel().IsMoving() && W.Feet().Size2D() < 0.5);
				W.Run(GoYaw(0.0), 0.65);
				W.Run(FMurimHeroIntent{}, 0.9);
				TestTrue(Name(TEXT("then shuts"), EMurimHeroGait::Idle), Door->GetDoorModel().IsFullyClosed());
				W.Run(GoYaw(180.0), 1.1);
				TestTrue(Name(TEXT("and is solid again"), EMurimHeroGait::Jog), W.Feet().X > 30.0);
				Door->Destroy();
			}
		}
	}
	return !HasAnyErrors();
}

// T-ENG-41: Water, a hole and the edge of the map all end with the hero standing on the last safe ground, camera
// behind.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroRescueTest, "Murim.Runtime.Hero.T_ENG_41_AlwaysComesBack",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroRescueTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	W.AddBox(FVector(-2000.0, 0.0, FloorZ + 7.5), FVector(300.0, 300.0, 7.5));
	W.AddBox(FVector(-3300.0, 0.0, FloorZ + 5.0), FVector(300.0, 300.0, 5.0));
	W.AddBox(FVector(7500.0, 2500.0, FloorZ - 20.0), FVector(1500.0, 100.0, 20.0));
	W.AddBox(FVector(8000.0, 0.0, -100.0), FVector(1500.0, 1500.0, 20.0));
	W.AddBox(FVector(22500.0, 0.0, FloorZ - 50.0), FVector(2000.0, 3000.0, 50.0));

	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const int32 BaseRescues = W.Hero->GetRescueCount();
		const FString Step = FString::Printf(TEXT(" at 1/%d s"), FMath::RoundToInt32(1.0 / Dt));
		W.Place(5000.0, 0.0, 0.0);
		int32 WetFrames = 0;
		while (W.Hero->GetRescueCount() == BaseRescues && WetFrames < 2000)
		{
			W.Step(GoYaw(0.0, EMurimHeroGait::Sprint));
			++WetFrames;
		}
		const FVector Back = W.Feet();
		TestTrue(TEXT("T-ENG-41 the water sends the hero back") + Step, W.Hero->GetRescueCount() == BaseRescues + 1);
		TestTrue(FString::Printf(TEXT("T-ENG-41 to dry ground 1.5 m or more from the edge, at %.0f"), Back.X) + Step,
		         FMath::Abs(Back.Z - FloorZ) < 0.5 && Back.X <= 6000.0 - 150.0 && Back.X > 5500.0);
		TestTrue(FString::Printf(TEXT("T-ENG-41 facing inland, at %.0f"), W.Motion().FacingYawDeg) + Step,
		         FMath::Abs(FMath::FindDeltaAngleDegrees(W.Motion().FacingYawDeg, 180.0)) < 5.0);
		W.Run(GoYaw(0.0, EMurimHeroGait::Sprint), 0.2);
		TestTrue(TEXT("T-ENG-41 standing") + Step, FVector::Dist(W.Feet(), Back) < 0.5);
		const double Behind = FMath::Abs(
		    FMath::FindDeltaAngleDegrees(W.Hero->GetHeroCamera()->GetPose().YawDeg, W.Hero->GetActorRotation().Yaw));
		TestTrue(TEXT("T-ENG-41 camera behind") + Step, Behind < 1.0);
		W.Run(GoYaw(180.0), 1.0);
		TestTrue(TEXT("T-ENG-41 under control") + Step,
		         W.Feet().X < Back.X - 200.0 && W.Hero->GetRescueCount() == BaseRescues + 1);

		// A kerb is never remembered, though the hero stands on its edge for a while.
		W.Place(-2500.0, 0.0, 0.0);
		for (int32 Frame = 0; Frame < 1000 && W.Feet().X < -2300.0; ++Frame)
		{
			W.Step(GoYaw(0.0, EMurimHeroGait::Walk));
		}
		W.Run(FMurimHeroIntent{}, 0.7);
		TestTrue(FString::Printf(TEXT("T-ENG-41 on the kerb at %.0f, remembers %.0f"), W.Feet().X,
		                         W.Hero->GetLastSafeFeetCm().X) +
		             Step,
		         FMath::Abs(W.Feet().X + 2300.0) < 45.0 && W.Hero->GetLastSafeFeetCm().X < -2350.0);

		// Nor is a low one, wherever across its edge she stands. Beside it and on top of it the ground is level.
		const double KerbStep = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5) ? 20.0 : 40.0;
		for (double Away = -80.0; Away <= 80.0; Away += KerbStep)
		{
			W.Place(-3600.0 + Away, 0.0, 0.0, FloorZ + 10.0);
			W.Run(FMurimHeroIntent{}, 0.1);
			TestEqual(FString::Printf(TEXT("T-ENG-41 level ground %.0f cm from a low kerb"), Away) + Step,
			          W.Hero->GetHeroMovement()->StandsOnLevelGround(0.0), FMath::Abs(Away) > 55.0);
		}

		// Off the end of a long narrow pier she comes back to the pier, 10 m or less away, not to the quay it starts
		// from.
		W.Place(6200.0, 2500.0, 0.0);
		for (int32 Frame = 0; Frame < 2000 && W.Hero->GetRescueCount() == BaseRescues + 1; ++Frame)
		{
			W.Step(GoYaw(0.0, EMurimHeroGait::Sprint));
		}
		const FVector OnPier = W.Feet();
		TestTrue(FString::Printf(TEXT("T-ENG-41 back on the pier at %s"), *OnPier.ToCompactString()) + Step,
		         W.Hero->GetRescueCount() == BaseRescues + 2 && FMath::Abs(OnPier.Z - FloorZ) < 0.5 &&
		             OnPier.X > 9000.0 - 1250.0 && OnPier.X < 9000.0 - 40.0 && FMath::Abs(OnPier.Y - 2500.0) < 45.0);

		// Put down over the water, where the only floor is the bed below it. That must not become safe ground.
		const double Dry = W.Hero->GetLastSafeFeetCm().Z;
		W.Place(8000.0, 0.0, 0.0, -80.0);
		TestTrue(TEXT("T-ENG-41 the water bed is not safe ground") + Step, W.Hero->GetLastSafeFeetCm().Z == Dry);
		W.Run(FMurimHeroIntent{}, 0.7);
		TestEqual(TEXT("T-ENG-41 one rescue from the water bed, not one after another") + Step,
		          W.Hero->GetRescueCount(), BaseRescues + 3);
		TestTrue(FString::Printf(TEXT("T-ENG-41 back on dry ground at %s"), *W.Feet().ToCompactString()) + Step,
		         FMath::Abs(W.Feet().Z - FloorZ) < 0.5 && W.Hero->GetHeroMovement()->IsMovingOnGround());

		W.Hero->FellOutOfWorld(*GetDefault<UDamageType>());
		TestTrue(TEXT("T-ENG-41 a hole in the world does not take the hero") + Step,
		         IsValid(W.Hero) && !W.Hero->IsActorBeingDestroyed() && W.Hero->GetRescueCount() == BaseRescues + 4);

		// The map edge, on ground that runs past it.
		W.Place(21500.0, 300.0, 0.0);
		W.Run(GoYaw(0.0), 3.4);
		TestTrue(FString::Printf(TEXT("T-ENG-41 the edge turns the hero, at %.0f, %.0f"), W.Feet().X, W.Feet().Y) +
		             Step,
		         W.Feet().X < 22500.0 && W.Feet().X > 21700.0 && FMath::Abs(W.Feet().Y - 300.0) > 500.0);
		TestTrue(FString::Printf(TEXT("T-ENG-41 and she runs on along it at %.0f cm/s"), W.SpeedCmPerSec) + Step,
		         W.SpeedCmPerSec > 370.0);
		TestEqual(TEXT("T-ENG-41 without a rescue") + Step, W.Hero->GetRescueCount(), BaseRescues + 4);
		W.Run(GoYaw(180.0), 1.8);
		TestTrue(TEXT("T-ENG-41 and lets the hero leave") + Step, W.Feet().X < 22000.0 - 200.0);

		// Every jump of the body is a cut for the player who watches it, and nothing else is.
		APlayerController* Viewer = W.World->SpawnActor<APlayerController>();
		if (TestTrue(TEXT("T-ENG-41 a viewer with a camera") + Step, Viewer && Viewer->PlayerCameraManager))
		{
			APlayerCameraManager* View = Viewer->PlayerCameraManager;
			Viewer->SetViewTarget(W.Hero);
			W.Place(0.0, 0.0, 0.0);
			TestTrue(TEXT("T-ENG-41 being placed cuts the view") + Step, View->bGameCameraCutThisFrame);
			View->bGameCameraCutThisFrame = false;
			W.Run(GoYaw(0.0), 0.5);
			TestFalse(TEXT("T-ENG-41 walking does not") + Step, View->bGameCameraCutThisFrame);
			W.Hero->FellOutOfWorld(*GetDefault<UDamageType>());
			TestTrue(TEXT("T-ENG-41 a rescue a few metres away does") + Step, View->bGameCameraCutThisFrame);
			View->bGameCameraCutThisFrame = false;
			Viewer->SetViewTarget(Viewer);
			W.Place(100.0, 0.0, 0.0);
			TestFalse(TEXT("T-ENG-41 not while the player looks at something else") + Step,
			          View->bGameCameraCutThisFrame);
			Viewer->Destroy();
		}
	}
	return !HasAnyErrors();
}

// T-ENG-41: Pausing freezes the hero and goes on without a jump. PlaceAt finds the floor. The walk toggle lasts.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPauseTest, "Murim.Runtime.Hero.T_ENG_41_PausePlaceAndToggle",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroPauseTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	W.bUseWorldTick = true; // Pause freeze verifies engine tick gating end-to-end.
	W.AddBox(FVector(4000.0, 0.0, FloorZ + 450.0), FVector(200.0, 200.0, 450.0));
	W.AddBox(FVector(2000.0, 0.0, FloorZ + 150.0), FVector(20.0, 1500.0, 150.0));
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		for (const double Off : {-40.0, 0.0, 40.0})
		{
			W.Place(0.0, 0.0, 45.0, FloorZ + Off);
			TestTrue(FString::Printf(TEXT("T-ENG-41 floor found from %.0f"), Off),
			         FMath::Abs(W.Feet().Z - FloorZ) < 0.5);
			TestTrue(TEXT("T-ENG-41 faces the way asked"), FMath::Abs(W.Motion().FacingYawDeg - 45.0) < 1.0e-3);
		}
		// Put down lower than she stood before, as after a rescue, she stands there. The old floor is not a ledge to
		// fall from.
		for (const EMurimHeroGait Gait :
		     {EMurimHeroGait::Idle, EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			if (!bCanonicalDt && Gait != EMurimHeroGait::Idle && Gait != EMurimHeroGait::Sprint)
			{
				continue;
			}
			W.Place(4000.0, 0.0, 0.0, FloorZ + 900.0);
			W.Run(GoYaw(0.0, EMurimHeroGait::Walk), 0.1);
			W.Place(3000.0, 0.0, 180.0);
			double AirSec = 0.0;
			for (double Time = 0.0; Time < 0.4; Time += Dt)
			{
				W.Step(Gait == EMurimHeroGait::Idle ? FMurimHeroIntent{} : GoYaw(180.0, Gait));
				AirSec += W.Hero->GetHeroMovement()->IsMovingOnGround() && W.Motion().bGrounded ? 0.0 : Dt;
			}
			TestTrue(
			    Label(*FString::Printf(TEXT("T-ENG-41 put down from 9 m higher: %.3f s in the air"), AirSec), Dt, Gait),
			    AirSec == 0.0);
		}
		FMurimHeroIntent Press = GoYaw(0.0, EMurimHeroGait::Sprint);
		W.Place(-2000.0, 0.0, 0.0);
		W.Run(Press, 0.8);
		Press.bJumpPressed = true;
		W.Step(Press);
		Press.bJumpPressed = false;
		W.Run(Press, 0.2);
		const FMurimHeroMotion Before = W.Motion();
		const FVector FeetBefore = W.Feet();
		W.Hero->SetSimulationPaused(true);
		W.Run(FMurimHeroIntent{}, 0.6);
		TestTrue(TEXT("T-ENG-41 frozen"), W.Feet() == FeetBefore && W.Motion().SpeedCmPerSec == Before.SpeedCmPerSec &&
		                                      W.Motion().Stride01 == Before.Stride01 &&
		                                      W.Motion().Phase == Before.Phase);
		W.Hero->SetSimulationPaused(false);
		W.Step(Press);
		TestTrue(TEXT("T-ENG-41 goes on where it was"),
		         FMath::Abs(W.MovedCm.Size2D() - 590.0 * Dt) < 1.0 &&
		             FMath::Abs(W.Motion().VerticalCmPerSec - Before.VerticalCmPerSec) < 1000.0 * Dt);

		const FMurimHeroIntent Walk = GoYaw(180.0, EMurimHeroGait::Walk);
		W.Run(Walk, 1.4);
		TestTrue(TEXT("T-ENG-41 still walking after the jump"),
		         W.Motion().bWalkToggled && FMath::Abs(W.SpeedCmPerSec - 140.0) < 2.0);

		// A wall met at 45 degrees turns the legs along it. Met square on, it stops the hero.
		W.Place(1700.0, -800.0, 45.0);
		W.Run(GoYaw(45.0), 1.8);
		TestTrue(FString::Printf(TEXT("T-ENG-41 along a wall at %.0f cm/s, facing %.0f"), W.SpeedCmPerSec,
		                         W.Motion().FacingYawDeg),
		         W.SpeedCmPerSec > 300.0 && FMath::Abs(W.Motion().FacingYawDeg - 90.0) < 3.0);
		W.Place(1800.0, 0.0, 0.0);
		W.Run(GoYaw(0.0), 1.2);
		TestTrue(TEXT("T-ENG-41 stands at a wall"), W.SpeedCmPerSec < 1.0 && W.Motion().Phase == EMurimHeroPhase::Idle);
	}
	return !HasAnyErrors();
}

// T-ENG-41: At every angle she runs along a wall the way she faces, or stands in front of it. She once slid sideways
// along it at angles that were too square to turn her and too flat to stop her.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroWallAnglesTest, "Murim.Runtime.Hero.T_ENG_41_WallAtEveryAngle",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroWallAnglesTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	constexpr double FaceX = 1980.0;
	W.AddBox(FVector(FaceX + 20.0, 0.0, FloorZ + 150.0), FVector(20.0, 4000.0, 150.0));
	double LongestSec = 0.0;
	double WorstDeg = 0.0;
	const auto Watch = [&](double YawDeg, EMurimHeroGait Gait, double Seconds)
	{
		double AsideSec = LongestSec = WorstDeg = 0.0;
		for (double Time = 0.0; Time < Seconds; Time += W.Dt)
		{
			W.Step(GoYaw(YawDeg, Gait));
			const double GoesDeg = FMath::RadiansToDegrees(FMath::Atan2(W.MovedCm.Y, W.MovedCm.X));
			const double OffDeg = FMath::Abs(FMath::FindDeltaAngleDegrees(GoesDeg, W.Motion().FacingYawDeg));
			const bool bAside = W.SpeedCmPerSec > 30.0 && OffDeg > 20.0;
			AsideSec = bAside ? AsideSec + W.Dt : 0.0;
			LongestSec = FMath::Max(LongestSec, AsideSec);
			WorstDeg = bAside ? FMath::Max(WorstDeg, OffDeg) : WorstDeg;
		}
	};
	const auto Stands = [&W]() { return W.SpeedCmPerSec < 1.0 && W.Motion().Phase == EMurimHeroPhase::Idle; };
	// Posts that stand out from the wall. She goes round them without a stop.
	const TPair<double, double> Posts[] = {{-3300.0, 5.0}, {-2500.0, 11.0}, {-1700.0, 20.0}};
	for (const TPair<double, double>& Post : Posts)
	{
		W.AddBox(FVector(FaceX, Post.Key, FloorZ + 150.0), FVector(Post.Value, 15.0, 150.0));
		for (const double Dt : HeroTimeSteps)
		{
			W.Dt = Dt;
			for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
			{
				for (int32 Run = 0; Run < 21; ++Run)
				{
					const double IntoDeg = 30.0 + 15.0 * (Run % 3);
					W.Place(FaceX - 80.0, Post.Key - 260.0 - 17.0 * (Run / 3), 90.0);
					double IdleSec = 0.0;
					for (double Time = 0.0; Time < 4.0 && W.Hero->GetFeetCm().Y < Post.Key + 80.0; Time += W.Dt)
					{
						W.Step(GoYaw(90.0 - IntoDeg, Gait));
						IdleSec += Time > 0.2 && W.Motion().Phase == EMurimHeroPhase::Idle ? W.Dt : 0.0;
					}
					const FString Case =
					    Label(*FString::Printf(TEXT("T-ENG-41 a post %.0f cm out, run %d"), Post.Value, Run), Dt, Gait);
					TestTrue(Case + FString::Printf(TEXT(": %.0f cm past it"), W.Hero->GetFeetCm().Y - Post.Key),
					         W.Hero->GetFeetCm().Y >= Post.Key + 80.0);
					TestTrue(Case + FString::Printf(TEXT(": stands for %.2f s"), IdleSec), IdleSec <= 0.0);
				}
			}
		}
	}
	// A post by itself stops her only where her middle would hit it.
	W.AddBox(FVector(-3000.0, -2000.0, FloorZ + 150.0), FVector(15.0, 15.0, 150.0));
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (double AsideCm = -52.0; AsideCm < 53.0; AsideCm += 4.0)
			{
				W.Place(-3300.0, -2000.0 + AsideCm, 0.0);
				Watch(0.0, Gait, Gait == EMurimHeroGait::Walk ? 3.4 : 1.8);
				const bool bPassed = W.Hero->GetFeetCm().X > -2950.0;
				const FString Case =
				    Label(*FString::Printf(TEXT("T-ENG-41 a post met %.0f cm aside"), AsideCm), Dt, Gait);
				TestTrue(Case + FString::Printf(TEXT(": %.0f cm past it"), W.Hero->GetFeetCm().X + 3000.0),
				         FMath::Abs(AsideCm) < 13.0   ? Stands()
				         : FMath::Abs(AsideCm) > 19.0 ? bPassed
				                                      : bPassed || Stands());
				TestTrue(Case + FString::Printf(TEXT(": goes %.0f degrees aside for %.3f s"), WorstDeg, LongestSec),
				         LongestSec <= 0.05 + 1.0e-6);
			}
		}
	}
	// She stands at the wall while the camera swings a little to either side.
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const TPair<double, double>& Swing : {TPair<double, double>{0.0, 24.0}, TPair<double, double>{8.0, 20.0}})
		{
			W.Place(FaceX - 200.0, 0.0, Swing.Key);
			Watch(Swing.Key, EMurimHeroGait::Sprint, 1.2);
			double Fastest = 0.0;
			for (double Time = 0.0; Time < 6.0; Time += W.Dt)
			{
				const double YawDeg = Swing.Key + Swing.Value * FMath::Sin(UE_DOUBLE_TWO_PI * Time / 1.5);
				W.Step(GoYaw(YawDeg, EMurimHeroGait::Sprint));
				Fastest = FMath::Max(Fastest, W.SpeedCmPerSec);
			}
			TestTrue(Label(*FString::Printf(TEXT("T-ENG-41 the camera swings by %.0f: up to %.0f cm/s"), Swing.Value,
			                                Fastest),
			               Dt, EMurimHeroGait::Sprint),
			         Fastest < 1.0);
		}
	}
	// A second wall 20 m along the first one leans back over her way.
	constexpr double CornerY = 2000.0;
	const FRotator Leans(0.0, 131.0, 0.0);
	W.AddBox(FVector(FaceX, CornerY, FloorZ + 150.0) + Leans.RotateVector(FVector(1400.0, -20.0, 0.0)),
	         FVector(1500.0, 20.0, 150.0), Leans);
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (double YawDeg = 26.0; YawDeg < 86.0; YawDeg += 6.0)
			{
				W.Place(FaceX - 60.0, CornerY - 450.0, 90.0);
				Watch(YawDeg, Gait, 1.6);
				const bool bGoesOn =
				    W.SpeedCmPerSec > 0.95 * W.SetSpeed(Gait) && FMath::Abs(W.Motion().FacingYawDeg - Leans.Yaw) < 3.0;
				const FString Case =
				    Label(*FString::Printf(TEXT("T-ENG-41 into a corner at %.0f degrees"), YawDeg), Dt, Gait);
				TestTrue(
				    Case + FString::Printf(TEXT(": %.0f cm/s, facing %.0f"), W.SpeedCmPerSec, W.Motion().FacingYawDeg),
				    YawDeg < 62.0 ? Stands() : bGoesOn || (YawDeg < 67.0 && Stands()));
				TestTrue(Case + FString::Printf(TEXT(": goes %.0f degrees aside for %.3f s"), WorstDeg, LongestSec),
				         LongestSec <= 0.05 + 1.0e-6);
			}
		}
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (double YawDeg = -87.0; YawDeg < 88.0; YawDeg += 3.0)
			{
				const double Ahead = FMath::Cos(FMath::DegreesToRadians(YawDeg));
				const double RunCm = Gait == EMurimHeroGait::Walk ? 60.0 : 260.0;
				W.Place(FaceX - 35.0 - RunCm * Ahead, 0.0, YawDeg);
				Watch(YawDeg, Gait, 1.4);
				const bool bRuns = W.SpeedCmPerSec > 0.95 * W.SetSpeed(Gait) &&
				                   FMath::Abs(FMath::Abs(W.Motion().FacingYawDeg) - 90.0) < 3.0;
				const FString Case = Label(*FString::Printf(TEXT("T-ENG-41 a wall at %.0f degrees"), YawDeg), Dt, Gait);
				// Met nearly square on it stops her, and at a slant she runs along it. In between either will do.
				const double AsideDeg = FMath::Abs(YawDeg);
				TestTrue(
				    Case + FString::Printf(TEXT(": %.0f cm/s, facing %.0f"), W.SpeedCmPerSec, W.Motion().FacingYawDeg),
				    AsideDeg <= 21.0 ? Stands() : bRuns || (AsideDeg < 27.0 && Stands()));
				TestTrue(Case + FString::Printf(TEXT(": goes %.0f degrees aside for %.3f s"), WorstDeg, LongestSec),
				         LongestSec <= 0.05 + 1.0e-6);
			}
		}
	}
	// A shut door is a wall as well.
	constexpr double DoorX = -1200.0;
	W.AddDoor(EMurimDoorVariant::SingleHinged, FVector(DoorX, -80.0, FloorZ), 90.0, 160.0, 1);
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (double YawDeg = -72.0; YawDeg < 73.0; YawDeg += 9.0)
			{
				const double Rad = FMath::DegreesToRadians(YawDeg);
				const double RunCm = Gait == EMurimHeroGait::Walk ? 60.0 : 260.0;
				W.Place(DoorX - 35.0 - RunCm * FMath::Cos(Rad), -RunCm * FMath::Sin(Rad), YawDeg);
				Watch(YawDeg, Gait, 1.4);
				const FString Case =
				    Label(*FString::Printf(TEXT("T-ENG-41 a shut door at %.0f degrees"), YawDeg), Dt, Gait);
				TestTrue(Case + FString::Printf(TEXT(": %.0f cm/s"), W.SpeedCmPerSec),
				         FMath::Abs(YawDeg) <= 21.0 ? Stands() : W.SpeedCmPerSec > 0.95 * W.SetSpeed(Gait));
				TestTrue(Case + FString::Printf(TEXT(": goes %.0f degrees aside for %.3f s"), WorstDeg, LongestSec),
				         LongestSec <= 0.05 + 1.0e-6);
			}
		}
	}
	return !HasAnyErrors();
}

// T-ENG-41: She runs along a wall and the camera turns into it. The wall is close, but there is room the way she goes,
// so she makes her ordinary stop. Only then does she come round to face it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroWallCameraTest, "Murim.Runtime.Hero.T_ENG_41_CameraTurnsIntoTheWall",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroWallCameraTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	constexpr double FaceX = 1980.0;
	constexpr double AlongYawDeg = 45.0; // Of the key, while she runs along the wall at 90
	W.AddBox(FVector(FaceX + 20.0, 0.0, FloorZ + 150.0), FVector(20.0, 4000.0, 150.0));
	const auto IsAside = [&W]()
	{
		const double GoesDeg = FMath::RadiansToDegrees(FMath::Atan2(W.MovedCm.Y, W.MovedCm.X));
		return W.SpeedCmPerSec > 30.0 &&
		       FMath::Abs(FMath::FindDeltaAngleDegrees(GoesDeg, W.Motion().FacingYawDeg)) > 20.0;
	};
	const auto StopSec = [&W](EMurimHeroGait Gait)
	{
		const FMurimHeroMovementConfig& C = W.Hero->GetHeroMovement()->GetHeroConfig();
		return Gait == EMurimHeroGait::Walk     ? C.WalkStopSec
		       : Gait == EMurimHeroGait::Sprint ? C.SprintStopSec
		                                        : C.JogStopSec;
	};
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const EMurimHeroGait Gait : HeroGaits)
		{
			for (const double GapCm : {1.0, 4.0, 10.0, 20.0})
			{
				for (const double IntoDeg : {-15.0, 0.0, 16.0})
				{
					for (const double SwingDegPerSec : {90.0, 240.0, 1.0e6})
					{
						W.Place(FaceX - 34.0 - GapCm, -2500.0, 90.0);
						W.Run(GoYaw(AlongYawDeg, Gait), 0.8);
						const FString Case = Label(
						    *FString::Printf(TEXT("T-ENG-41 %.0f cm from a wall, the key swings to %.0f at %.0f/s"),
						                     GapCm, IntoDeg, SwingDegPerSec),
						    Dt, Gait);
						TestTrue(Case + TEXT(": runs along it first"), W.SpeedCmPerSec > 0.95 * W.SetSpeed(Gait));
						double YawDeg = AlongYawDeg;
						double StoppingSec = 0.0;
						double Hardest = 0.0;
						double AsideSec = 0.0;
						double LongestSec = 0.0;
						bool bStood = false;
						for (double Time = 0.0; Time < 2.0; Time += Dt)
						{
							const double Before = W.SpeedCmPerSec;
							YawDeg = FMath::Max(IntoDeg, YawDeg - SwingDegPerSec * Dt);
							W.Step(GoYaw(YawDeg, Gait));
							Hardest = bStood ? Hardest : FMath::Max(Hardest, Before - W.SpeedCmPerSec);
							// Afterwards she comes round to the wall in a few small steps of their own.
							bStood |= W.Motion().SpeedCmPerSec <= 0.0;
							StoppingSec += bStood ? 0.0 : (W.Motion().Phase == EMurimHeroPhase::Stop ? Dt : 0.0);
							AsideSec = IsAside() ? AsideSec + Dt : 0.0;
							LongestSec = FMath::Max(LongestSec, AsideSec);
						}
						StoppingSec += Dt; // The step that ends the stop already says that she stands
						TestTrue(Case + FString::Printf(TEXT(": stops in %.3f s"), StoppingSec),
						         bStood && FMath::Abs(StoppingSec - StopSec(Gait)) <= Dt + 1.0e-6);
						TestTrue(Case + FString::Printf(TEXT(": loses %.0f cm/s in a step"), Hardest),
						         Hardest <= 1.1 * W.SetSpeed(Gait) / StopSec(Gait) * Dt);
						TestTrue(Case + FString::Printf(TEXT(": goes aside for %.3f s"), LongestSec),
						         LongestSec <= 0.05 + 1.0e-6);
						TestTrue(Case + FString::Printf(TEXT(": ends facing %.0f at %.0f cm/s"),
						                                W.Motion().FacingYawDeg, W.SpeedCmPerSec),
						         W.SpeedCmPerSec < 1.0 && FMath::Abs(W.Motion().FacingYawDeg - IntoDeg) < 26.0);
					}
				}
			}
		}
	}
	// She runs level with the wall at a measured distance, on either side of her, and the key swings to it at once.
	// Within her stopping distance she brakes along the wall. She does not turn in first and then stop short.
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const EMurimHeroGait Gait : HeroGaits)
		{
			for (const double GapCm : {4.0, 20.0, 30.0, 50.0})
			{
				for (const double Way : {90.0, -90.0})
				{
					for (const double IntoDeg : {-16.0, 0.0, 16.0})
					{
						const double AtX = FaceX - 34.0 - GapCm;
						W.Place(AtX, Way > 0.0 ? -2500.0 : 2500.0, Way);
						W.Run(GoYaw(Way, Gait), 0.8);
						const FString Case =
						    Label(*FString::Printf(
						              TEXT("T-ENG-41 level with a wall %.0f cm to her %s, the key %.0f degrees off it"),
						              GapCm, Way > 0.0 ? TEXT("left") : TEXT("right"), IntoDeg),
						          Dt, Gait);
						TestTrue(Case + FString::Printf(TEXT(": %.2f cm to it, %.0f cm/s"), FaceX - 34.0 - W.Feet().X,
						                                W.SpeedCmPerSec),
						         FMath::Abs(W.Feet().X - AtX) < 0.1 && W.SpeedCmPerSec > 0.95 * W.SetSpeed(Gait));
						double StoppingSec = 0.0;
						double Hardest = 0.0;
						double InCm = 0.0; // Nearer to the wall before she stands
						double UsualSec = StopSec(Gait);
						bool bStood = false;
						for (double Time = 0.0; Time < 2.0; Time += Dt)
						{
							const double Before = W.SpeedCmPerSec;
							W.Step(GoYaw(IntoDeg, Gait));
							Hardest = bStood ? Hardest : FMath::Max(Hardest, Before - W.SpeedCmPerSec);
							InCm = bStood ? InCm : W.Feet().X - AtX;
							bStood |= W.Motion().SpeedCmPerSec <= 0.0;
							const bool bStops = !bStood && W.Motion().Phase == EMurimHeroPhase::Stop;
							// A walk is slower by then, in the sharp turn, and a slower one takes less time to stop.
							UsualSec = bStops && StoppingSec == 0.0 && Gait == EMurimHeroGait::Walk
							               ? StopSec(Gait) * FMath::Min(1.0, Before / W.SetSpeed(Gait))
							               : UsualSec;
							StoppingSec += bStops ? Dt : 0.0;
						}
						StoppingSec += Dt;
						TestTrue(Case + FString::Printf(TEXT(": stops in %.3f s"), StoppingSec),
						         bStood && FMath::Abs(StoppingSec - UsualSec) <= Dt + 1.0e-6);
						TestTrue(Case + FString::Printf(TEXT(": loses %.0f cm/s in a step"), Hardest),
						         Hardest <= 1.1 * W.SetSpeed(Gait) / StopSec(Gait) * Dt);
						const bool bNear = GapCm < FMath::Max(25.0, 0.5 * W.SetSpeed(Gait) * StopSec(Gait));
						TestTrue(Case + FString::Printf(TEXT(": %.1f cm nearer as she stops"), InCm),
						         !bNear || InCm < 0.5);
						TestTrue(Case + FString::Printf(TEXT(": ends facing %.0f, %.0f cm from it at %.0f cm/s"),
						                                W.Motion().FacingYawDeg, FaceX - 34.0 - W.Feet().X,
						                                W.SpeedCmPerSec),
						         W.SpeedCmPerSec < 1.0 && W.Motion().Phase == EMurimHeroPhase::Idle &&
						             FMath::Abs(W.Motion().FacingYawDeg - IntoDeg) < 26.0);
					}
				}
			}
		}
	}
	// Whether she brakes along the wall or turns in first depends on how far it is and not on the frame rate.
	for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
	{
		const bool bJog = Gait == EMurimHeroGait::Jog;
		// She can only begin to stop on a step. At a jog she turns by 19 degrees in one of 33 ms and 5 in one of 8 ms,
		// at a sprint by 13 and 3. So far apart two frame rates may be, and no further.
		const double MostApartCm = bJog ? 24.0 : 27.0;
		const double MostApartDeg = bJog ? 25.0 : 17.0;
		for (double GapCm = bJog ? 36.0 : 70.0; GapCm < (bJog ? 65.5 : 105.5); GapCm += bJog ? 1.0 : 2.5)
		{
			for (const double IntoDeg : {-16.0, 0.0, 16.0})
			{
				double InCm[3] = {};
				double StoppingSec[3] = {};
				double TurnedDeg[3] = {};
				for (int32 Rate = 0; Rate < 3; ++Rate)
				{
					W.Dt = HeroTimeSteps[Rate];
					const double AtX = FaceX - 34.0 - GapCm;
					W.Place(AtX, -2500.0, 90.0);
					W.Run(GoYaw(90.0, Gait), 0.8);
					bool bStood = false;
					for (double Time = 0.0; Time < 1.5; Time += W.Dt)
					{
						W.Step(GoYaw(IntoDeg, Gait));
						const bool bStops = W.Motion().Phase == EMurimHeroPhase::Stop;
						if (!bStops && StoppingSec[Rate] > 0.0)
						{
							bStood = W.Motion().SpeedCmPerSec <= 0.0;
							break;
						}
						StoppingSec[Rate] += bStops ? W.Dt : 0.0;
						TurnedDeg[Rate] = 90.0 - W.Motion().FacingYawDeg;
						InCm[Rate] = W.Feet().X - AtX;
					}
					// The last step of the ramp has already left Stop.
					const bool bBraked = StoppingSec[Rate] > 0.0;
					StoppingSec[Rate] += bStood ? W.Dt : 0.0;
					TestTrue(FString::Printf(
					             TEXT("T-ENG-41 %s at %.0f Hz, %.1f cm from the wall, key %.0f, stops in %.3f s"),
					             bJog ? TEXT("jog") : TEXT("sprint"), 1.0 / W.Dt, GapCm, IntoDeg, StoppingSec[Rate]),
					         bBraked && bStood && FMath::Abs(StoppingSec[Rate] - StopSec(Gait)) <= W.Dt + 1.0e-6);
				}
				const auto Apart = [](const double(&Of)[3])
				{ return FMath::Max3(Of[0], Of[1], Of[2]) - FMath::Min3(Of[0], Of[1], Of[2]); };
				const FString Case = FString::Printf(
				    TEXT("T-ENG-41 %s level with a wall %.1f cm away, the key %.0f degrees off it, at 30, 60 and 120 "
				         "fps: "
				         "%.1f, %.1f, %.1f cm nearer, turned %.0f, %.0f, %.0f, stops in %.3f, %.3f, %.3f s"),
				    bJog ? TEXT("jog") : TEXT("sprint"), GapCm, IntoDeg, InCm[0], InCm[1], InCm[2], TurnedDeg[0],
				    TurnedDeg[1], TurnedDeg[2], StoppingSec[0], StoppingSec[1], StoppingSec[2]);
				AddInfo(Case);
				TestTrue(Case, Apart(InCm) <= MostApartCm && Apart(TurnedDeg) <= MostApartDeg &&
				                   Apart(StoppingSec) <= HeroTimeSteps[0] + 1.0e-6);
			}
		}
	}
	// A hand on the mouse is never quite still. At no angle does that make her stop and go.
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const EMurimHeroGait Gait : HeroGaits)
		{
			for (double YawDeg = 14.0; YawDeg < 27.0; YawDeg += 0.5)
			{
				for (const double TremblesDeg : {0.3, 1.5})
				{
					W.Place(FaceX - 38.0, -3500.0, 90.0);
					W.Run(GoYaw(AlongYawDeg, Gait), 0.6);
					int32 Stops = 0;
					bool bWasStopping = false;
					double Sign = 1.0;
					for (double Time = 0.0; Time < 2.0; Time += Dt)
					{
						Sign = -Sign;
						W.Step(GoYaw(YawDeg + Sign * TremblesDeg, Gait));
						const bool bStopping = W.Motion().Phase == EMurimHeroPhase::Stop;
						Stops += bStopping && !bWasStopping ? 1 : 0;
						bWasStopping = bStopping;
					}
					const FString Case =
					    Label(*FString::Printf(TEXT("T-ENG-41 the mouse trembles by %.1f at %.1f degrees: %d stops, "
					                                "then %.0f cm/s"),
					                           TremblesDeg, YawDeg, Stops, W.SpeedCmPerSec),
					          Dt, Gait);
					const bool bRuns = Stops == 0 && W.SpeedCmPerSec > 0.95 * W.SetSpeed(Gait);
					const bool bStands = Stops <= 2 && W.SpeedCmPerSec < 1.0; // The second ends the turn to the wall
					TestTrue(Case, YawDeg - TremblesDeg > 18.5   ? bRuns
					               : YawDeg + TremblesDeg < 17.5 ? bStands
					                                             : bRuns || bStands);
				}
			}
		}
	}
	// Put somewhere else, she forgets the wall she stood at and the one she ran along.
	W.Dt = 1.0 / 60.0;
	W.Place(FaceX - 38.0, 0.0, 0.0);
	W.Run(GoYaw(0.0), 0.3);
	W.Place(FaceX - 38.0, 0.0, 35.0);
	W.Run(GoYaw(35.0), 0.8);
	TestTrue(FString::Printf(TEXT("T-ENG-41 placed after a stand at a wall, she goes along it at %.0f cm/s"),
	                         W.SpeedCmPerSec),
	         W.SpeedCmPerSec > 0.95 * W.SetSpeed(EMurimHeroGait::Jog));
	W.Run(GoYaw(AlongYawDeg), 0.3);
	W.Place(FaceX - 38.0, 0.0, 20.0);
	W.Run(GoYaw(20.0), 0.8);
	TestTrue(
	    FString::Printf(TEXT("T-ENG-41 placed after a run along a wall, she stands at %.0f cm/s"), W.SpeedCmPerSec),
	    W.SpeedCmPerSec < 1.0);
	// A corner close ahead leaves no room for the whole stop. She pulls up before it and never runs into it.
	constexpr double CornerY = 2000.0;
	W.AddBox(FVector(FaceX - 200.0, CornerY + 20.0, FloorZ + 150.0), FVector(200.0, 20.0, 150.0));
	for (const double Dt : HeroTimeSteps)
	{
		W.Dt = Dt;
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (double TurnsAtCm = 40.0; TurnsAtCm < 200.0; TurnsAtCm += 12.0)
			{
				W.Place(FaceX - 38.0, CornerY - 600.0, 90.0);
				const auto LeftCm = [&]() { return CornerY - 34.0 - W.Feet().Y; };
				for (double Time = 0.0; Time < 3.0 && LeftCm() > TurnsAtCm; Time += Dt)
				{
					W.Step(GoYaw(AlongYawDeg, Gait));
				}
				double Least = LeftCm();
				for (double Time = 0.0; Time < 1.0; Time += Dt)
				{
					W.Step(GoYaw(0.0, Gait));
					Least = FMath::Min(Least, LeftCm());
				}
				TestTrue(Label(*FString::Printf(TEXT("T-ENG-41 turned to a wall %.0f cm before a corner: %.1f cm left, "
				                                     "%.0f cm/s"),
				                                TurnsAtCm, Least, W.SpeedCmPerSec),
				               Dt, Gait),
				         Least > 1.0 && W.SpeedCmPerSec < 1.0);
			}
		}
	}
	return !HasAnyErrors();
}

namespace
{
/** Loads the shipped map into its own game world, as T-ENG-34 does, and drives a hero of our own through it. */
struct FHeroCity
{
	bool Load()
	{
		PreviousGWorld = GWorld;
		bPreviousPlayInEditorWorld = GIsPlayInEditorWorld;
		GameInstance = NewObject<UGameInstance>(GEngine);
		GameInstance->AddToRoot();
		GameInstance->InitializeStandalone(TEXT("T_ENG_39_Standalone"));
		FWorldContext* const Context = GameInstance->GetWorldContext();
		if (FindPackage(nullptr, MurimAssetPaths::CrossingsMap) != nullptr)
		{
			Context->PIEInstance = 9;
#if WITH_EDITOR
			if (GIsEditor && !IsRunningGame())
			{
				Context->WorldType = EWorldType::PIE;
			}
#endif
		}
		FString Error;
		const bool bLoaded =
		    GEngine->LoadMap(*Context, FURL(nullptr, MurimAssetPaths::CrossingsMap, TRAVEL_Absolute), nullptr, Error);
		World = bLoaded ? Context->World() : nullptr;
		if (!World)
		{
			return false;
		}
		if (!AMurimGameMode::EnsureDetailSublevelLoaded(World))
		{
			return false; // Half of what she walks on and into would be missing
		}
		FinishHeroMoveStaticMeshCompilation();
		// The editor holds a walking character up for the first second of a world.
		for (int32 Frame = 0; Frame < 14; ++Frame)
		{
			++GFrameCounter;
			World->Tick(ELevelTick::LEVELTICK_All, 0.09f);
		}
		Hero = SpawnMovementHero(World, FVector(-17600.0, -3200.0, 300.0));
		return Hero != nullptr;
	}

	~FHeroCity()
	{
		if (World)
		{
			World->EndPlay(EEndPlayReason::Quit);
			GameInstance->Shutdown();
			World->RemoveFromRoot();
			World->DestroyWorld(false);
			GEngine->DestroyWorldContext(World);
		}
		if (GameInstance)
		{
			GameInstance->RemoveFromRoot();
		}
		if (PreviousGWorld)
		{
			GWorld = PreviousGWorld;
		}
		GIsPlayInEditorWorld = bPreviousPlayInEditorWorld;
	}

	/** Body, then rescue, doors and camera, in the engine's order, without the cost of the whole city's tick. */
	void Step(const FMurimHeroIntent& Intent)
	{
		const FVector Before = Hero->GetFeetCm();
		Hero->SetIntent(Intent);
		UMurimHeroMovementComponent* Body = Hero->GetHeroMovement();
		Body->TickComponent(static_cast<float>(Dt), LEVELTICK_All, &Body->PrimaryComponentTick);
		Hero->Tick(static_cast<float>(Dt));
		SpeedCmPerSec = FVector::Dist2D(Hero->GetFeetCm(), Before) / Dt;
		const bool bSnagged =
		    SpeedCmPerSec < 0.8 * Body->GetProposedSpeedCmPerSec() || Hero->GetMotion().Phase == EMurimHeroPhase::Idle;
		SnagSec = bSnagged ? SnagSec + Dt : 0.0;
		if (SnagSec > LongestSnagSec)
		{
			LongestSnagSec = SnagSec;
			SnagAt = Hero->GetFeetCm();
		}
		if (!Hero->GetMotion().bGrounded)
		{
			AirAt = AirSec == 0.0 ? Hero->GetFeetCm() : AirAt;
			AirSec += Dt;
		}
	}

	/** Heights of the visible ground each 5 cm along a line, for a report when a flight is not read. */
	FString Profile(const FVector& FromCm, const FVector& Way) const
	{
		FString Text;
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroTest), true, Hero);
		for (double Along = -80.0; Along <= 120.0; Along += 5.0)
		{
			const FVector At = FromCm + Way * Along;
			FHitResult Hit;
			const bool bHit = World->LineTraceSingleByChannel(Hit, At + FVector(0.0, 0.0, 80.0),
			                                                  At - FVector(0.0, 0.0, 95.0), ECC_Pawn, Params);
			Text += bHit ? FString::Printf(TEXT("%.0f "), 10.0 * (Hit.ImpactPoint.Z - FromCm.Z)) : FString(TEXT("- "));
		}
		return Text;
	}

	/**
	 * The first dip on this line between two steep sides: its depth under the lip of the far one, its width and the
	 * place of its near rim. False if there is none.
	 */
	bool FindGutter(const FVector& FromCm, const FVector& Way, double LengthCm, FVector& OutDeepWideAt) const
	{
		constexpr double LeastCm = 3.5; // Within a centimetre of the way
		constexpr double LipCm = 15.0;  // Its highest part is no further behind the far side
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroTest), false, Hero);
		double Before = 0.0;
		double LowestCm = 0.0;
		double RimAt = -1.0;
		double FarAt = -1.0;
		double HighestCm = -95.0;
		for (double Along = 0.0; Along <= LengthCm; Along += 1.0)
		{
			const FVector At = FromCm + Way * Along;
			FHitResult Hit;
			const bool bHit = World->LineTraceSingleByChannel(Hit, At + FVector(0.0, 0.0, 80.0),
			                                                  At - FVector(0.0, 0.0, 95.0), ECC_Pawn, Params);
			const double HeightCm = bHit ? Hit.ImpactPoint.Z - FromCm.Z : -95.0;
			if (FarAt >= 0.0)
			{
				HighestCm = FMath::Max(HighestCm, HeightCm);
				OutDeepWideAt = FVector(HighestCm - LowestCm, FarAt - RimAt, RimAt);
				if (Along >= FarAt + LipCm)
				{
					return true;
				}
				continue;
			}
			LowestCm = FMath::Min(LowestCm, HeightCm);
			if (Along > 0.0 && HeightCm < Before - LeastCm)
			{
				RimAt = Along;
				LowestCm = HeightCm;
			}
			else if (RimAt >= 0.0 && HeightCm > Before + LeastCm)
			{
				FarAt = Along;
				HighestCm = HeightCm;
			}
			Before = HeightCm;
		}
		return false;
	}

	void Start(const FVector& FeetCm, double YawDeg)
	{
		Hero->PlaceAt(FeetCm, YawDeg);
		SnagSec = LongestSnagSec = AirSec = 0.0;
	}

	/** Heads for each point in turn. False if one is not reached in good time. */
	bool Follow(TConstArrayView<FVector> Way, EMurimHeroGait Gait)
	{
		for (int32 Idx = 1; Idx < Way.Num(); ++Idx)
		{
			double Left = 4.0 + 3.0 * FVector::Dist2D(Way[Idx - 1], Way[Idx]) / 60.0;
			for (; FVector::Dist2D(Hero->GetFeetCm(), Way[Idx]) > 45.0; Left -= Dt)
			{
				const FVector Gap = Way[Idx] - Hero->GetFeetCm();
				if (Left < 0.0)
				{
					return false;
				}
				Step(GoYaw(FMath::RadiansToDegrees(FMath::Atan2(Gap.Y, Gap.X)), Gait));
			}
		}
		return FMath::Abs(Hero->GetFeetCm().Z - Way.Last().Z) < 60.0;
	}

	UGameInstance* GameInstance = nullptr;
	UWorld* World = nullptr;
	UWorld* PreviousGWorld = nullptr;
	bool bPreviousPlayInEditorWorld = false;
	AMurimHeroCharacter* Hero = nullptr;
	double Dt = 1.0 / 60.0;
	double SpeedCmPerSec = 0.0;
	double SnagSec = 0.0;
	double LongestSnagSec = 0.0;
	double AirSec = 0.0;
	FVector SnagAt = FVector::ZeroVector;
	FVector AirAt = FVector::ZeroVector;
};
} // namespace

namespace
{
/** An approach to the shop and a turn between a pillar and a wall. A single step
 *  of steering can start a pivot which the next step cancels at running speed. */
struct FFootTravel
{
	FHeroCity& City;
	USkeletalMeshComponent& Body;
	FVector Previous[2] = {};
	FVector LastStep[2] = {};
	double WorstCm = 0.0;
	double WorstSideChange = 0.0;
	int32 Seen = 0;

	void Move(const FMurimHeroIntent& Intent, double Seconds)
	{
		const FName Feet[] = {TEXT("foot_l"), TEXT("foot_r")};
		const int32 Frames = FMath::RoundToInt(Seconds / City.Dt);
		for (int32 Frame = 0; Frame < Frames; ++Frame)
		{
			++GFrameCounter;
			City.Step(Intent);
			Body.TickAnimation(static_cast<float>(City.Dt), false);
			Body.RefreshBoneTransforms();
			const FVector Pelvis = Body.GetSocketLocation(TEXT("pelvis"));
			const FVector Right = City.Hero->GetActorRightVector();
			for (int32 Side = 0; Side < 2; ++Side)
			{
				const FVector Now = Body.GetSocketLocation(Feet[Side]) - Pelvis;
				const FVector Step = Now - Previous[Side];
				if (Seen > 0)
				{
					WorstCm = FMath::Max(WorstCm, Step.Size());
				}
				if (Seen > 1)
				{
					// A one-frame flick can be two short steps in opposite directions. Project both on the same axis.
					const double Change = FVector::DotProduct(Step - LastStep[Side], Right) / City.Dt;
					WorstSideChange = FMath::Max(WorstSideChange, FMath::Abs(Change));
				}
				LastStep[Side] = Step;
				Previous[Side] = Now;
			}
			++Seen;
		}
	}
};

bool PutWallOnPier(FHeroCity& City, const FVector& Feet, const FRotator& Turn)
{
	AActor* Wall = City.World->SpawnActor<AActor>();
	if (!Wall)
	{
		return false;
	}
	UBoxComponent* Box = NewObject<UBoxComponent>(Wall);
	Box->SetBoxExtent(FVector(2400.0, 20.0, 150.0));
	Box->SetCollisionProfileName(TEXT("BlockAll"));
	Wall->SetRootComponent(Box);
	Box->RegisterComponent();
	// 34 cm capsule radius, 63 cm free, then half the thickness of the wall.
	return Wall->SetActorLocationAndRotation(Feet + Turn.RotateVector(FVector(0.0, 117.0, 150.0)), Turn);
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroShortTurnTest, "Murim.Runtime.Hero.T_ENG_48_InterruptedStride",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroShortTurnTest::RunTest(const FString&)
{
	FHeroCity City;
	if (!TestTrue(TEXT("The city loads for the stride check"), City.Load()))
	{
		return false;
	}
	USkeletalMeshComponent* Body = City.Hero->GetMesh();
	Body->SetAnimInstanceClass(UMurimHeroAnimInstance::StaticClass());
	Body->SetComponentTickEnabled(true);
	UMurimHeroAnimInstance* Anim = Cast<UMurimHeroAnimInstance>(Body->GetAnimInstance());
	if (!TestNotNull(TEXT("The running pose is available"), Anim) ||
	    !TestTrue(TEXT("Both feet and the pelvis are present"), Body->DoesSocketExist(TEXT("foot_l")) &&
	                                                                Body->DoesSocketExist(TEXT("foot_r")) &&
	                                                                Body->DoesSocketExist(TEXT("pelvis"))))
	{
		return false;
	}
	for (const bool bPier : {false, true})
	{
		const FVector Start = bPier ? FVector(-17700.0, -3400.0, FloorZ) : FVector(-18000.0, -4110.0, FloorZ);
		const double Yaw = bPier ? -26.0 : -12.0;
		if (bPier &&
		    !TestTrue(TEXT("A wall stands beside the turn"), PutWallOnPier(City, Start, FRotator(0.0, Yaw, 0.0))))
		{
			return false;
		}
		for (const double Dt : HeroTimeSteps)
		{
			City.Dt = Dt;
			City.Start(Start, Yaw);
			Anim->SnapPose();
			FFootTravel Travel{City, *Body};
			Travel.Move(FMurimHeroIntent{}, 0.35);
			Travel.Move(GoYaw(Yaw), bPier ? 1.6 : 3.05);
			Travel.Move(bPier ? GoYaw(Yaw + 90.0) : FMurimHeroIntent{}, bPier ? 1.2 : 1.3);
			const FString What =
			    FString::Printf(TEXT("%s at %.0f Hz, largest ankle step relative to the pelvis %.2f cm, "
			                         "sideways speed changes by %.1f cm/s in one frame"),
			                    bPier ? TEXT("Pier") : TEXT("Shop"), 1.0 / Dt, Travel.WorstCm, Travel.WorstSideChange);
			AddInfo(What);
			// A free foot moves faster than the body. Check that it swings through
			// the stride instead of crossing half of it in one frame.
			TestTrue(What, Travel.WorstCm > 100.0 * Dt && Travel.WorstCm < 1200.0 * Dt);
			TestTrue(What + TEXT(" without a sideways flick"), Travel.WorstSideChange < 1000.0);
		}
	}
	return !HasAnyErrors();
}

// T-ENG-39: In the city itself: public flights with treads or hulls as collision, the arch, indoor flights and house
// porches with one slope under their treads, up and down at each gait. Then three public walks without a snag.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCityWalkTest, "Murim.Runtime.Hero.T_ENG_39_CityFlightsAndWalks",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroCityWalkTest::RunTest(const FString& Parameters)
{
	FHeroCity City;
	if (!TestTrue(TEXT("T-ENG-39 the city loads"), City.Load()))
	{
		return false;
	}
	struct FCityFlight
	{
		const TCHAR* Name;
		FVector FootCm;
		double YawDeg, RunCm, ClimbCm, TreadCm;
	};
	const FCityFlight Flights[] = {
	    {TEXT("garden stair, treads"), FVector(16979.0, -13206.0, 2620.0), -44.2, 330.0, 200.0, 30.0},
	    {TEXT("boat stair, hulls"), FVector(4314.0, -6700.0, 884.0), 0.0, 260.0, 196.0, 26.0},
	    {TEXT("ridge stair, hulls"), FVector(13047.0, -21612.0, 2744.0), -4.8, 330.0, 200.0, 30.0},
	    {TEXT("south arch"), FVector(-6152.0, 5444.0, 400.0), 71.6, 450.0, 200.0, 45.0},
	    {TEXT("warehouse, indoors"), FVector(-5960.0, -4110.0, 430.0), -90.0, 648.0, 440.0, 27.0},
	    {TEXT("teahouse, indoors"), FVector(6380.0, -8820.0, 1565.0), 0.0, 655.0, 440.0, 27.3},
	    // First riser and treads as the meshes are built. The street buries the foot of the first porch.
	    {TEXT("porch D5-05"), FVector(11117.0, -15159.0, 2353.0), -103.2, 78.0, 60.0, 26.0},
	    {TEXT("porch D6-08"), FVector(-3899.0, 12055.0, 609.0), 136.1, 64.0, 45.0, 32.0},
	    {TEXT("porch D3-21, two risers"), FVector(-12270.0, -21667.0, 877.0), 84.4, 30.0, 27.0, 30.0},
	    // A paving joint in front of these three looks like one more riser, of an odd size.
	    {TEXT("porch D3-20, joint in front"), FVector(-9961.0, -22601.0, 910.0), -95.7, 31.0, 27.0, 31.0},
	    {TEXT("porch D3-38, joint in front"), FVector(-5954.5, -15025.6, 836.0), 79.8, 32.0, 27.0, 32.0},
	    {TEXT("porch D4-33, joint in front"), FVector(12932.6, 1907.8, 1396.0), 20.0, 31.0, 26.0, 31.0},
	    // An open slit in front of every riser, and more of them in the paving before it.
	    {TEXT("east quay pier, slits"), FVector(-789.0, -1200.0, 160.0), 180.0, 364.0, 240.0, 28.0}};
	for (int32 FlightIdx = 0; FlightIdx < UE_ARRAY_COUNT(Flights); ++FlightIdx)
	{
		const FCityFlight& Flight = Flights[FlightIdx];
		const FVector Up = FRotator(0.0, Flight.YawDeg, 0.0).Vector();
		// AC-006: cover all 6 (Walk/Jog/Sprint x up/down) on real indoor flight #4 (warehouse), plus orthogonal
		// coverage across all other 12 city flights (covering Walk, Jog, Sprint, up & down, slits, and porches).
		TArray<TPair<EMurimHeroGait, bool>> Passes;
		if (FlightIdx == 4)
		{
			for (const EMurimHeroGait G : HeroGaits)
			{
				Passes.Add(TPair<EMurimHeroGait, bool>(G, true));
				Passes.Add(TPair<EMurimHeroGait, bool>(G, false));
			}
		}
		else
		{
			const bool bUp = (FlightIdx % 2 == 0);
			EMurimHeroGait G = EMurimHeroGait::Jog;
			if (Flight.RunCm > 200.0)
			{
				G = FlightIdx == 1 ? EMurimHeroGait::Walk
				                   : ((FlightIdx % 3 == 0) ? EMurimHeroGait::Jog : EMurimHeroGait::Sprint);
			}
			else
			{
				const int32 Slot = FlightIdx % 3;
				G = Slot == 0 ? EMurimHeroGait::Walk : (Slot == 1 ? EMurimHeroGait::Jog : EMurimHeroGait::Sprint);
			}
			Passes.Add(TPair<EMurimHeroGait, bool>(G, bUp));
		}
		for (const TPair<EMurimHeroGait, bool>& Pass : Passes)
		{
			const EMurimHeroGait Gait = Pass.Key;
			const bool bUp = Pass.Value;
			{
				const FVector Foot = Flight.FootCm - Up * 70.0;
				const FVector Head = Flight.FootCm + Up * (Flight.RunCm + 50.0) + FVector(0.0, 0.0, Flight.ClimbCm);
				City.Start(bUp ? Foot : Head, Flight.YawDeg + (bUp ? 0.0 : 180.0));
				double OnSec = 0.0;
				double ReadSec = 0.0;
				double Covered = 0.0;
				double Set = 0.0;
				double Slowest = 1.0e6;
				double AllSec = 0.0;
				double SeenSec = 0.0;
				double Tread = 0.0;
				double BodyOffCm = 0.0;
				FString Missed;
				double Time = 0.0;
				const double Whole = Flight.RunCm + 90.0;
				double Now = 0.0;
				while (Time < 16.0 && Now < Whole)
				{
					City.Step(GoYaw(Flight.YawDeg + (bUp ? 0.0 : 180.0), Gait));
					Time += City.Dt;
					Now = FMath::Abs((City.Hero->GetFeetCm() - (bUp ? Foot : Head)) | Up);
					const FMurimHeroMotion& Motion = City.Hero->GetMotion();
					// Between the first riser and the last tread. A porch is all easing, so its lowest speed counts.
					const double Climbed = bUp ? Now - 70.0 : Now - 50.0;
					if (Climbed > 5.0 && Climbed < FMath::Max(Flight.RunCm - Flight.TreadCm, 0.8 * Flight.TreadCm))
					{
						Slowest = FMath::Min(Slowest, City.SpeedCmPerSec);
						AllSec += City.Dt;
						SeenSec += Motion.bStairs ? City.Dt : 0.0;
						Tread = Motion.bStairs ? Motion.TreadDepthCm : Tread;
						Set = Motion.bStairs ? City.Hero->GetHeroMovement()->GetSetSpeedCmPerSec() : Set;
						const double Line = FMath::Abs(City.Hero->GetHeroMovement()->GetVisualOffsetCm());
						BodyOffCm = FMath::Max(BodyOffCm, Line);
						if (!Motion.bStairs && Missed.IsEmpty())
						{
							Missed = City.Profile(City.Hero->GetFeetCm(), Up * (bUp ? 1.0 : -1.0));
						}
					}
					if (Now > FMath::Min(200.0, 0.6 * Whole) && Now < Whole - 90.0)
					{
						OnSec += City.Dt;
						ReadSec += Motion.bStairs ? City.Dt : 0.0;
						Covered += City.SpeedCmPerSec * City.Dt;
					}
				}
				const FString Case =
				    Label(*FString::Printf(TEXT("T-ENG-39 %s %s"), Flight.Name, bUp ? TEXT("up") : TEXT("down")),
				          City.Dt, Gait);
				const double Speed = Covered / FMath::Max(OnSec, 1.0e-6);
				AddInfo(Case + FString::Printf(
				                   TEXT(": %.1f of %.1f cm/s, slowest %.1f, tread %.1f of %.1f, read %.0f%% of the "
				                        "middle and %.0f%% of all, body up to %.1f cm off the feet, snag %.3f s"),
				                   Speed, Set, Slowest, Tread, Flight.TreadCm,
				                   100.0 * ReadSec / FMath::Max(OnSec, 1.0e-6),
				                   100.0 * SeenSec / FMath::Max(AllSec, 1.0e-6), BodyOffCm, City.LongestSnagSec));
				if (!Missed.IsEmpty())
				{
					AddInfo(Case + TEXT(": first missed, visible ground in mm from 80 cm behind to 120 cm ahead: ") +
					        Missed);
				}
				const double WantedZ = bUp ? Head.Z : Foot.Z;
				TestTrue(Case + FString::Printf(TEXT(": arrives at %s"), *City.Hero->GetFeetCm().ToCompactString()),
				         Now >= Whole && FMath::Abs(City.Hero->GetFeetCm().Z - WantedZ) < 30.0);
				TestTrue(Case + FString::Printf(TEXT(": %.3f s in the air from %s"), City.AirSec,
				                                *City.AirAt.ToCompactString()),
				         City.AirSec == 0.0);
				TestTrue(Case + FString::Printf(TEXT(": %.3f s snagged at %s"), City.LongestSnagSec,
				                                *City.SnagAt.ToCompactString()),
				         City.LongestSnagSec <= 0.1 + 1.0e-6);
				TestTrue(Case + FString::Printf(TEXT(": sees every tread, %.0f%%"),
				                                100.0 * SeenSec / FMath::Max(AllSec, 1.0e-6)),
				         AllSec > 0.0 && SeenSec > 0.95 * AllSec);
				TestTrue(Case + FString::Printf(TEXT(": tread %.1f of %.1f cm"), Tread, Flight.TreadCm),
				         FMath::Abs(Tread - Flight.TreadCm) <= 0.1 * Flight.TreadCm);
				if (Flight.RunCm < 200.0 && Gait != EMurimHeroGait::Sprint)
				{
					TestTrue(Case + FString::Printf(TEXT(": eases to %.1f of %.1f cm/s"), Slowest, Set),
					         Slowest <= 1.1 * Set && Slowest >= 0.9 * Set);
				}
				if (Flight.RunCm > 200.0)
				{
					TestTrue(Case + TEXT(": reads the flight"), ReadSec > 0.95 * OnSec);
					TestTrue(Case + FString::Printf(TEXT(": %.1f of %.1f cm/s"), Speed, Set),
					         FMath::Abs(Speed - Set) <= 0.1 * Set);
				}
			}
		}
	}

	// A gutter 8 cm deep before the silk shop D2-011. The side of the slab behind it leans in under its top. Three
	// lines across it, there and back.
	constexpr double GutterRunCm = 320.0;
	for (const double AsideCm : {-12.0, 0.0, 32.0})
	{
		constexpr double AcrossDeg = 122.0;
		const FVector Across = FRotator(0.0, AcrossDeg, 0.0).Vector();
		const FVector From = FVector(-6149.0, -871.0, 403.0) + FRotator(0.0, 212.0, 0.0).Vector() * AsideCm;
		FVector DeepWideAt = FVector::ZeroVector;
		const bool bThere = City.FindGutter(From, Across, GutterRunCm, DeepWideAt);
		const FString Line = FString::Printf(TEXT("T-ENG-39 a gutter %.0f aside: %.1f cm deep, %.0f wide, %.0f ahead"),
		                                     AsideCm, DeepWideAt.X, DeepWideAt.Y, DeepWideAt.Z);
		AddInfo(Line + TEXT(", visible ground in mm: ") + City.Profile(From, Across) + TEXT("/ ") +
		        City.Profile(From + Across * 200.0, Across));
		TestTrue(Line, bThere && DeepWideAt.X > 6.0 && DeepWideAt.X < 14.0);
		for (const double Dt : HeroTimeSteps)
		{
			City.Dt = Dt;
			for (const EMurimHeroGait Gait : HeroGaits)
			{
				FVector Begin = From;
				for (const bool bBack : {false, true})
				{
					const double YawDeg = AcrossDeg + (bBack ? 180.0 : 0.0);
					City.Start(Begin, YawDeg);
					const auto Gone = [&]() { return FVector::Dist2D(City.Hero->GetFeetCm(), Begin); };
					for (double Time = 0.0; Time < 4.0 && Gone() < GutterRunCm; Time += Dt)
					{
						City.Step(GoYaw(YawDeg, Gait));
					}
					TestTrue(Label(*FString::Printf(
					                   TEXT("T-ENG-39 over a gutter %s, %.0f aside: %.0f cm, %.3f s snagged at %s"),
					                   bBack ? TEXT("back") : TEXT("out"), AsideCm, Gone(), City.LongestSnagSec,
					                   *City.SnagAt.ToCompactString()),
					               Dt, Gait),
					         Gone() >= GutterRunCm && City.LongestSnagSec <= 0.1 + 1.0e-6);
					Begin = From + Across * GutterRunCm;
				}
			}
		}
	}
	City.Dt = 1.0 / 60.0;

	// Setting off from representative flights (treads, indoors, slits) at every time step.
	constexpr int32 StartFlights[] = {0, 4, 12};
	for (const double Dt : HeroTimeSteps)
	{
		City.Dt = Dt;
		for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(StartFlights); ++Idx)
		{
			const FCityFlight& Flight = Flights[StartFlights[Idx]];
			const FVector Up = FRotator(0.0, Flight.YawDeg, 0.0).Vector();
			const EMurimHeroGait Gait = HeroGaits[Idx % UE_ARRAY_COUNT(HeroGaits)];
			City.Start(Flight.FootCm - Up * (70.0 + 0.7 * Idx), Flight.YawDeg);
			for (double Time = 0.0; Time < 0.5; Time += Dt)
			{
				City.Step(GoYaw(Flight.YawDeg, Gait));
			}
			TestTrue(Label(*FString::Printf(TEXT("T-ENG-39 sets off to the %s: %.3f s in the air from %s"), Flight.Name,
			                                City.AirSec, *City.AirAt.ToCompactString()),
			               Dt, Gait),
			         City.AirSec == 0.0);
		}
	}
	City.Dt = 1.0 / 60.0;

	const TArray<FVector> Walks[] = {
	    {FVector(-6300.0, 5000.0, 400.0), FVector(-5763.0, 6611.0, 800.0), FVector(-5510.0, 7370.0, 800.0),
	     FVector(-4897.0, 9209.0, 560.0), FVector(-4200.0, 11300.0, 560.0), FVector(-1500.0, 9200.0, 640.0),
	     FVector(500.0, 6200.0, 720.0), FVector(2500.0, 3200.0, 840.0), FVector(3900.0, 1100.0, 940.0),
	     FVector(4900.0, -400.0, 1000.0), FVector(4900.0, -1600.0, 1000.0), FVector(7700.0, -1600.0, 1000.0)},
	    {FVector(-10700.0, -5800.0, 360.0), FVector(-8500.0, -9100.0, 623.0), FVector(-8400.0, -14900.0, 800.0),
	     FVector(-5597.0, -17400.0, 800.0)},
	    {FVector(-4200.0, 11300.0, 560.0), FVector(-1600.0, 14000.0, 800.0), FVector(-2431.0, 14443.0, 827.0),
	     FVector(-4600.0, 15600.0, 1200.0), FVector(-4600.0, 17600.0, 2000.0), FVector(-6600.0, 19500.0, 2400.0)}};
	const TCHAR* const WalkNames[] = {TEXT("arch to hall"), TEXT("freight road"), TEXT("pilgrim stair")};
	struct FCityWalkPlan
	{
		int32 Walk;
		bool bBack;
		EMurimHeroGait Gait;
	};
	// Covers all 3 walks, both directions (out & back), and both Jog & Sprint orthogonally.
	// Use 30 Hz step for the long cross-city routes (30/60/120 Hz stair cadence is verified above).
	City.Dt = 1.0 / 30.0;
	const FCityWalkPlan WalkPlans[] = {
	    {0, false, EMurimHeroGait::Sprint}, {1, false, EMurimHeroGait::Jog}, {2, true, EMurimHeroGait::Sprint}};
	for (const FCityWalkPlan& Plan : WalkPlans)
	{
		TArray<FVector> Way = Walks[Plan.Walk];
		if (Plan.bBack)
		{
			Algo::Reverse(Way);
		}
		const FVector First = Way[1] - Way[0];
		City.Start(Way[0], FMath::RadiansToDegrees(FMath::Atan2(First.Y, First.X)));
		const int32 Rescues = City.Hero->GetRescueCount();
		const bool bArrived = City.Follow(Way, Plan.Gait);
		const FString Case = Label(
		    *FString::Printf(TEXT("T-ENG-39 %s %s"), WalkNames[Plan.Walk], Plan.bBack ? TEXT("back") : TEXT("out")),
		    City.Dt, Plan.Gait);
		TestTrue(Case + FString::Printf(TEXT(": arrives, last at %s"), *City.Hero->GetFeetCm().ToCompactString()),
		         bArrived && City.Hero->GetRescueCount() == Rescues);
		TestTrue(Case + FString::Printf(TEXT(": longest snag %.3f s at %s"), City.LongestSnagSec,
		                                *City.SnagAt.ToCompactString()),
		         City.LongestSnagSec <= 0.1 + 1.0e-6);
		TestTrue(Case +
		             FString::Printf(TEXT(": %.3f s in the air from %s"), City.AirSec, *City.AirAt.ToCompactString()),
		         City.AirSec == 0.0);
	}
	City.Dt = 1.0 / 60.0;

	// The configured start: open paving, facing down the quay, with nothing near the body or the lens.
	const FMurimHeroMovementConfig& Config = City.Hero->GetHeroMovement()->GetHeroConfig();
	City.Start(FVector(Config.StartFeetCm.X, Config.StartFeetCm.Y, Config.StartFeetCm.Z), Config.StartYawDeg);
	const FVector Feet = City.Hero->GetFeetCm();
	AddInfo(FString::Printf(TEXT("T-ENG-39 the start stands at %s"), *Feet.ToCompactString()));
	TestTrue(TEXT("T-ENG-39 the start is on the paving"), FMath::Abs(Feet.Z - Config.StartFeetCm.Z) < 45.0);
	City.Follow({Feet, Feet + FRotator(0.0, Config.StartYawDeg, 0.0).Vector() * 700.0}, EMurimHeroGait::Jog);
	TestTrue(FString::Printf(TEXT("T-ENG-39 with room to set off: snagged %.3f s at %s"), City.LongestSnagSec,
	                         *City.SnagAt.ToCompactString()),
	         City.LongestSnagSec <= 0.1);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroFloorCacheExactXYTest,
                                 "Murim.Runtime.HeroLegs.FloorCacheExactXYAcrossRiserAndEdge",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroFloorCacheExactXYTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	// 1. Riser inside a single 2 cm cache cell [0, 2): X < 1.0 is at FloorZ, X >= 1.0 rises +20 cm.
	W.AddBox(FVector(101.0, 0.0, FloorZ + 10.0), FVector(100.0, 100.0, 10.0));
	// 2. Open drop ledge inside a single 2 cm cache cell [6000, 6002): X < 6001.0 misses, X >= 6001.0 hits at +300 cm.
	W.AddBox(FVector(6101.0, 0.0, FloorZ + 290.0), FVector(100.0, 100.0, 10.0));
	W.Place(-500.0, 0.0, 0.0);

	// Order A -> B across riser inside cell 0
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector HitLo = FVector::ZeroVector, HitHi = FVector::ZeroVector, Norm = FVector::UpVector;
		TestTrue(TEXT("Riser A->B low side hits"),
		         Floor.FindTop(FVector(0.1, 0.0, FloorZ + 10.0), 40.0, 40.0, HitLo, Norm));
		TestTrue(TEXT("Riser A->B high side hits"),
		         Floor.FindTop(FVector(1.9, 0.0, FloorZ + 10.0), 40.0, 40.0, HitHi, Norm));
		TestEqual(TEXT("Riser A->B low Z"), HitLo.Z, FloorZ, 0.5);
		TestEqual(TEXT("Riser A->B high Z"), HitHi.Z, FloorZ + 20.0, 0.5);
	}
	// Order B -> A across riser inside cell 0
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector HitHi = FVector::ZeroVector, HitLo = FVector::ZeroVector, Norm = FVector::UpVector;
		TestTrue(TEXT("Riser B->A high side hits"),
		         Floor.FindTop(FVector(1.9, 0.0, FloorZ + 10.0), 40.0, 40.0, HitHi, Norm));
		TestTrue(TEXT("Riser B->A low side hits"),
		         Floor.FindTop(FVector(0.1, 0.0, FloorZ + 10.0), 40.0, 40.0, HitLo, Norm));
		TestEqual(TEXT("Riser B->A high Z"), HitHi.Z, FloorZ + 20.0, 0.5);
		TestEqual(TEXT("Riser B->A low Z"), HitLo.Z, FloorZ, 0.5);
	}
	// Open edge: Miss -> Hit and Hit -> Miss inside cell [6000, 6002)
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector Hit = FVector::ZeroVector, Norm = FVector::UpVector;
		TestFalse(TEXT("Edge Miss->Hit off-ledge misses"),
		          Floor.FindTop(FVector(6000.1, 0.0, FloorZ + 300.0), 20.0, 20.0, Hit, Norm));
		TestTrue(TEXT("Edge Miss->Hit on-ledge hits"),
		         Floor.FindTop(FVector(6001.9, 0.0, FloorZ + 300.0), 20.0, 20.0, Hit, Norm));
		TestEqual(TEXT("Edge Miss->Hit ledge Z"), Hit.Z, FloorZ + 300.0, 0.5);
	}
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector Hit = FVector::ZeroVector, Norm = FVector::UpVector;
		TestTrue(TEXT("Edge Hit->Miss on-ledge hits"),
		         Floor.FindTop(FVector(6001.9, 0.0, FloorZ + 300.0), 20.0, 20.0, Hit, Norm));
		TestFalse(TEXT("Edge Hit->Miss off-ledge misses"),
		          Floor.FindTop(FVector(6000.1, 0.0, FloorZ + 300.0), 20.0, 20.0, Hit, Norm));
	}
	// Sub-millimeter separation (0.02 cm) across the riser at X = 1.0 in both query orders must NOT alias.
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector HitLo = FVector::ZeroVector, HitHi = FVector::ZeroVector, Norm = FVector::UpVector;
		TestTrue(TEXT("Tight riser A->B low side (0.99) hits"),
		         Floor.FindTop(FVector(0.99, 0.0, FloorZ + 10.0), 40.0, 40.0, HitLo, Norm));
		TestTrue(TEXT("Tight riser A->B high side (1.01) hits"),
		         Floor.FindTop(FVector(1.01, 0.0, FloorZ + 10.0), 40.0, 40.0, HitHi, Norm));
		TestEqual(TEXT("Tight riser A->B low Z"), HitLo.Z, FloorZ, 0.5);
		TestEqual(TEXT("Tight riser A->B high Z"), HitHi.Z, FloorZ + 20.0, 0.5);
	}
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector HitHi = FVector::ZeroVector, HitLo = FVector::ZeroVector, Norm = FVector::UpVector;
		TestTrue(TEXT("Tight riser B->A high side (1.01) hits"),
		         Floor.FindTop(FVector(1.01, 0.0, FloorZ + 10.0), 40.0, 40.0, HitHi, Norm));
		TestTrue(TEXT("Tight riser B->A low side (0.99) hits"),
		         Floor.FindTop(FVector(0.99, 0.0, FloorZ + 10.0), 40.0, 40.0, HitLo, Norm));
		TestEqual(TEXT("Tight riser B->A high Z"), HitHi.Z, FloorZ + 20.0, 0.5);
		TestEqual(TEXT("Tight riser B->A low Z"), HitLo.Z, FloorZ, 0.5);
	}
	// Sub-millimeter separation (0.02 cm) across the open drop edge at X = 6001.0 in both orders must NOT alias.
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector Hit = FVector::ZeroVector, Norm = FVector::UpVector;
		TestFalse(TEXT("Tight edge Miss->Hit off-ledge (6000.99) misses"),
		          Floor.FindTop(FVector(6000.99, 0.0, FloorZ + 300.0), 20.0, 20.0, Hit, Norm));
		TestTrue(TEXT("Tight edge Miss->Hit on-ledge (6001.01) hits"),
		         Floor.FindTop(FVector(6001.01, 0.0, FloorZ + 300.0), 20.0, 20.0, Hit, Norm));
		TestEqual(TEXT("Tight edge Miss->Hit ledge Z"), Hit.Z, FloorZ + 300.0, 0.5);
	}
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector Hit = FVector::ZeroVector, Norm = FVector::UpVector;
		TestTrue(TEXT("Tight edge Hit->Miss on-ledge (6001.01) hits"),
		         Floor.FindTop(FVector(6001.01, 0.0, FloorZ + 300.0), 20.0, 20.0, Hit, Norm));
		TestFalse(TEXT("Tight edge Hit->Miss off-ledge (6000.99) misses"),
		          Floor.FindTop(FVector(6000.99, 0.0, FloorZ + 300.0), 20.0, 20.0, Hit, Norm));
	}
	// Strict Z-window containment on exact repeated XY: window strictly above surface must NOT reuse cached hit.
	{
		FMurimHeroWorldFloor Floor(W.World, W.Hero, false);
		FVector Hit = FVector::ZeroVector, Norm = FVector::UpVector;
		TestTrue(TEXT("Exact XY wide query hits"),
		         Floor.FindTop(FVector(1.9, 0.0, FloorZ + 20.0), 40.0, 40.0, Hit, Norm));
		TestTrue(TEXT("Exact XY inner sub-window reuses hit"),
		         Floor.FindTop(FVector(1.9, 0.0, FloorZ + 20.0), 25.0, 25.0, Hit, Norm));
		TestFalse(TEXT("Exact XY window strictly above surface misses"),
		          Floor.FindTop(FVector(1.9, 0.0, FloorZ + 40.0), 5.0, 5.0, Hit, Norm));
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroDoorBubbleReachGrowthTest,
                                 "Murim.Runtime.Hero.DoorProximityBubbleHandlesReachGrowth",
                                 GMurimHeroWorldTestFlags)
bool FMurimHeroDoorBubbleReachGrowthTest::RunTest(const FString& Parameters)
{
	FHeroWorld W(*this, HeroTimeSteps[0]);
	// Populate >= DoorBubbleMinCount (8) doors so the proximity bubble activates while standing.
	for (int32 i = 0; i < 8; ++i)
	{
		W.AddDoor(EMurimDoorVariant::SingleHinged, FVector(5000.0 + i * 250.0, 2000.0, FloorZ), 90.0, 160.0, 10 + i);
	}
	// Place target door ahead at X = 740 cm (outside standing ProximityCm = 700 cm, inside sprint reach as hero runs).
	W.AddDoor(EMurimDoorVariant::SingleHinged, FVector(740.0, -80.0, FloorZ), 90.0, 160.0, 1);
	W.Place(0.0, 0.0, 0.0);
	W.Run(FMurimHeroIntent{}, 0.25);
	TestFalse(TEXT("Standing 740 cm away has no door target yet"), W.Hero->GetDoorTargetInfo().bHasTarget);

	// Sprint toward the door: reach grows from 350 cm to ~510 cm, breaking the standing bubble early enough to target.
	bool bTargetedBeforeStandingReach = false;
	for (int32 Step = 0; Step < 90; ++Step)
	{
		W.Step(GoYaw(0.0, EMurimHeroGait::Sprint));
		const double DistToDoor = 740.0 - W.Feet().X;
		if (W.Hero->GetDoorTargetInfo().bHasTarget && DistToDoor > 360.0)
		{
			bTargetedBeforeStandingReach = true;
			break;
		}
	}
	TestTrue(TEXT("Sprinting hero detects target door past standing reach (bubble respects ReachCm growth)"),
	         bTargetedBeforeStandingReach);
	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
