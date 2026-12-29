#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "Hero/MurimHeroSurface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "MurimCrossingsValidator.h"
#include "Settings/MurimUserSettings.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif
#include "Tests/MurimCityDataScope.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UObject/Package.h"
#include "World/MurimInteriorShelterVolume.h"

namespace MurimHeroCameraRuntimeTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
constexpr double Frame60 = 1.0 / 60.0;
constexpr double WallCm = 20.0;
constexpr double LongestMoveCm = 15.0;

FVector Vec(const FMurimVec3& V)
{
	return FVector(V.X, V.Y, V.Z);
}

/**
 * An empty world. Named after the city's map it also loads the city's own building data, as the game does. It has to
 * play before anything in it ticks: actors that were never initialised get no tick of their own and no end of play, and
 * what they leave behind breaks the next garbage collection.
 */
struct FTestStage : FMurimScopedTestWorld
{
	explicit FTestStage(bool bCity, bool bPlays = false) : FMurimScopedTestWorld(bPlays)
	{
		if (!bCity || !World)
		{
			return;
		}
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
		static int32 Made = 0; // A destroyed world keeps its package until the next collection
		UPackage* Package =
		    CreatePackage(*FString::Printf(TEXT("/Temp/HeroCameraTest%d/L_ShuangjinCrossings"), Made++));
		World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("L_ShuangjinCrossings"), Package);
		GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
	}
};

/** Solid within this distance, by the hulls that the playtest asks or by the triangles that are drawn. */
bool IsSolidWithin(const UWorld* World, const FVector& Place, float Cm)
{
	for (const bool bDrawn : {false, true})
	{
		if (World->OverlapAnyTestByObjectType(Place, FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic),
		                                      FCollisionShape::MakeSphere(Cm),
		                                      FCollisionQueryParams(SCENE_QUERY_STAT(MurimHeroCameraTest), bDrawn)))
		{
			return true;
		}
	}
	return false;
}

/** The same for the drawn triangles alone, which is what a picture shows of a post. */
bool IsDrawnWithin(const UWorld* World, const FVector& Place, float Cm)
{
	return World->OverlapAnyTestByObjectType(Place, FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic),
	                                         FCollisionShape::MakeSphere(Cm),
	                                         FCollisionQueryParams(SCENE_QUERY_STAT(MurimHeroCameraTest), true));
}

/** A hero moved by hand, so that only the view is under test. */
struct FSet
{
	explicit FSet(bool bCity = false, bool bPlays = false) : Scope(bCity, bPlays) {}

	FTestStage Scope;
	AMurimHeroCharacter* Hero = nullptr;
	UMurimHeroCameraComponent* Camera = nullptr;
	FVector Feet = FVector::ZeroVector;
	double WorstMoveCm = 0.0; // Farthest the lens went in one frame, apart from pulling in
	bool bWentThroughWall = false;
	bool bSawInsideHead = false;

	bool Init()
	{
		if (Scope.World)
		{
			Hero = Scope.World->SpawnActorDeferred<AMurimHeroCharacter>(
			    AMurimHeroCharacter::StaticClass(), FTransform::Identity, nullptr, nullptr,
			    ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			if (Hero)
			{
				// Camera tests verify lens/fade/framing without running skeletal animation clip loads or pose ticks.
				if (USkeletalMeshComponent* Body = Hero->GetMesh())
				{
					Body->SetAnimInstanceClass(nullptr);
					Body->SetComponentTickEnabled(false);
				}
				Hero->FinishSpawning(FTransform::Identity);
			}
		}
		Camera = Hero ? Hero->GetHeroCamera() : nullptr;
		if (Camera)
		{
			Camera->Configure(FMurimHeroCameraConfig{});
			Camera->SetOptions(FMurimHeroCameraOptions{});
			Box(FVector(0.0, 0.0, -WallCm), FVector(5000.0, 5000.0, WallCm)); // Ground at Z 0
		}
		return Camera != nullptr;
	}

	/** Solid like a wall of the city. Centre and half size. */
	UBoxComponent* Box(const FVector& Centre, const FVector& Half, double YawDeg = 0.0)
	{
		AActor* Actor = Scope.World->SpawnActor<AActor>();
		UBoxComponent* Shape = NewObject<UBoxComponent>(Actor);
		Shape->SetBoxExtent(Half);
		Shape->SetCollisionProfileName(TEXT("BlockAll"));
		Actor->SetRootComponent(Shape);
		Shape->SetWorldLocationAndRotation(Centre, FRotator(0.0, YawDeg, 0.0));
		Shape->RegisterComponent();
		return Shape;
	}

	/** Four walls and a ceiling round the origin, with the building's dry volume. Inner size in cm. */
	void Room(double SizeX, double SizeY, double DoorWidth = 0.0)
	{
		const double X = SizeX * 0.5 + WallCm;
		const double Y = SizeY * 0.5 + WallCm;
		Box(FVector(X, 0.0, 150.0), FVector(WallCm, Y + WallCm, 150.0));
		Box(FVector(0.0, Y, 150.0), FVector(X + WallCm, WallCm, 150.0));
		Box(FVector(0.0, -Y, 150.0), FVector(X + WallCm, WallCm, 150.0));
		Box(FVector(0.0, 0.0, 300.0 + WallCm), FVector(X + WallCm, Y + WallCm, WallCm));
		if (DoorWidth <= 0.0)
		{
			Box(FVector(-X, 0.0, 150.0), FVector(WallCm, Y + WallCm, 150.0));
		}
		else
		{
			const double Pier = (Y + WallCm - DoorWidth * 0.5) * 0.5;
			Box(FVector(-X, DoorWidth * 0.5 + Pier, 150.0), FVector(WallCm, Pier, 150.0));
			Box(FVector(-X, -DoorWidth * 0.5 - Pier, 150.0), FVector(WallCm, Pier, 150.0));
			Box(FVector(-X, 0.0, 260.0), FVector(WallCm, DoorWidth * 0.5, 40.0));
		}
		AMurimInteriorShelterVolume* Dry = Scope.World->SpawnActor<AMurimInteriorShelterVolume>();
		Dry->ConfigureShelterBox(TEXT("TestHouse"), FVector(0.0, 0.0, 150.0), FVector(X + WallCm, Y + WallCm, 160.0));
	}

	void Place(const FVector& InFeet, double YawDeg)
	{
		MoveBody(InFeet);
		Camera->SnapBehindHero(YawDeg);
	}

	void MoveBody(const FVector& InFeet)
	{
		Feet = InFeet;
		Hero->SetActorLocation(InFeet + (Hero->GetActorLocation() - Hero->GetFeetCm()));
	}

	/** One frame of the camera, with every rule that holds everywhere checked on the way. */
	const FMurimHeroCameraPose& Step(double YawStepDeg = 0.0, double Dt = Frame60)
	{
		const FMurimHeroCameraPose Before = Camera->GetPose();
		if (YawStepDeg != 0.0)
		{
			Camera->AddLookCounts(YawStepDeg / FMurimHeroCameraConfig{}.MouseDegPerCount, 0.0);
		}
		Camera->StepCamera(Dt);
		const FMurimHeroCameraPose& Pose = Camera->GetPose();
		if (Pose.DistanceCm >= Before.DistanceCm - 0.01)
		{
			WorstMoveCm = FMath::Max(WorstMoveCm, FVector::Dist(Vec(Before.LensCm), Vec(Pose.LensCm)));
		}
		// The picture's corner is 15 cm from the lens at most, so that much around it has to be free
		bWentThroughWall |= IsSolidWithin(Scope.World, Vec(Pose.LensCm), 15.0f);
		const double ToAxis = FVector::Dist2D(Vec(Pose.LensCm), Feet);
		bSawInsideHead |= ToAxis < 45.0 && Pose.HeroOpacity > 0.0;
		return Pose;
	}

	void Settle(double Seconds = 1.5)
	{
		for (int32 Left = FMath::RoundToInt32(Seconds / Frame60); Left > 0; --Left)
		{
			Step();
		}
	}

	/** Head inside the picture at 16:9, or the hero faded enough that the lens is seen to be too close. */
	bool IsHeadOrFadeValid() const
	{
		const FMurimHeroCameraPose& Pose = Camera->GetPose();
		if (Pose.HeroOpacity < 1.0)
		{
			return true;
		}
		const FVector To = Feet + FVector(0.0, 0.0, 155.0) - Vec(Pose.LensCm);
		const FVector Local = FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0).UnrotateVector(To);
		const double TanX = FMath::Tan(FMath::DegreesToRadians(Pose.FovDeg * 0.5));
		return Local.X > 0.0 && FMath::Abs(Local.Y) < Local.X * TanX &&
		       FMath::Abs(Local.Z) < Local.X * TanX * 9.0 / 16.0;
	}
};

/** A real piece of the city, solid as the assembly makes it. */
UStaticMeshComponent* AddCityPiece(UWorld* World, const TCHAR* GroupAndName,
                                   const FTransform& Place = FTransform::Identity)
{
	const FString Path = FString::Printf(TEXT("/Game/Shuangjin/Meshes/%s"), GroupAndName);
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
	if (!Mesh)
	{
		return nullptr;
	}
#if WITH_EDITOR
	FStaticMeshCompilingManager::Get().FinishCompilation({Mesh}); // A mesh still compiling gets no body
#endif
	AActor* Actor = World->SpawnActor<AActor>();
	UStaticMeshComponent* Piece = NewObject<UStaticMeshComponent>(Actor);
	Piece->SetStaticMesh(Mesh);
	Piece->SetCollisionProfileName(TEXT("BlockAll"));
	Actor->SetRootComponent(Piece);
	Piece->SetWorldTransform(Place);
	Piece->RegisterComponent();
	return Piece;
}

/** The same piece as the city's assembly places it: one instance in a batch whose own origin lies elsewhere. */
void AddCityBatch(UWorld* World, const TCHAR* GroupAndName)
{
	const UStaticMeshComponent* Single = AddCityPiece(World, GroupAndName);
	if (!Single)
	{
		return;
	}
	const FVector Middle = Single->Bounds.Origin;
	UStaticMesh* Mesh = Single->GetStaticMesh();
	Single->GetOwner()->Destroy();
	AActor* Actor = World->SpawnActor<AActor>();
	UInstancedStaticMeshComponent* Batch = NewObject<UInstancedStaticMeshComponent>(Actor);
	Batch->SetWorldLocation(Middle);
	Batch->SetStaticMesh(Mesh);
	Batch->SetCollisionProfileName(TEXT("BlockAll"));
	Actor->SetRootComponent(Batch);
	Batch->RegisterComponent();
	Batch->AddInstance(FTransform::Identity, true);
}

/** Where an 18 cm probe first meets this very piece, whatever the camera makes of it. */
TOptional<FVector> FindSolid(const UWorld* World, const UPrimitiveComponent* Piece, const FVector& From,
                             const FVector& To)
{
	TArray<FHitResult> Found;
	World->SweepMultiByObjectType(Found, From, To, FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic),
	                              FCollisionShape::MakeSphere(18.0f));
	const FHitResult* Hit =
	    Found.FindByPredicate([Piece](const FHitResult& One) { return One.GetComponent() == Piece; });
	return Hit ? TOptional<FVector>(Hit->Location) : TOptional<FVector>();
}

/** What a probe meets on the full way to the lens, for a failed check to show. */
FString DescribeWay(const UWorld* World, const FMurimHeroCameraPose& Pose, const FVector& Feet)
{
	const FVector Follow = Vec(Pose.FollowPointCm);
	const FVector Whole = (Vec(Pose.LensCm) - Follow) * Pose.WantedDistanceCm / FMath::Max(1.0, Pose.DistanceCm);
	FString Text = FString::Printf(TEXT(" [feet %s, lens %s from them, distance %.0f of %.0f, pulled in %d"),
	                               *Feet.ToCompactString(), *(Vec(Pose.LensCm) - Feet).ToCompactString(),
	                               Pose.DistanceCm, Pose.WantedDistanceCm, Pose.bPulledIn ? 1 : 0);
	TArray<FHitResult> Found;
	World->SweepMultiByObjectType(Found, Follow, Follow + Whole, FQuat::Identity,
	                              FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(18.0f));
	for (const FHitResult& Hit : Found)
	{
		Text +=
		    FString::Printf(TEXT("; %s at %s from the feet, normal %s, %.0f cm along, inside %d"),
		                    *GetNameSafe(Hit.GetActor()), *(FVector(Hit.ImpactPoint) - Feet).ToCompactString(),
		                    *FVector(Hit.ImpactNormal).ToCompactString(), Hit.Distance, Hit.bStartPenetrating ? 1 : 0);
	}
	return Text + TEXT("]");
}
} // namespace MurimHeroCameraRuntimeTest

// T-ENG-42: Back into every corner of a 4 m and a 3 m room and turn right round, both shoulders, at 90 degrees a
// second.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraCornersT42Test, "Murim.Runtime.HeroCamera.T_ENG_42_RoomCorners",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraCornersT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	for (const double Size : {400.0, 300.0})
	{
		FSet Set;
		if (!TestTrue(TEXT("T-ENG-42 hero and camera"), Set.Init()))
		{
			return false;
		}
		Set.Room(Size, Size);
		const double Corner = Size * 0.5 - 36.0;
		bool bHeadLost = false;
		for (int32 Case = 0; Case < 8; ++Case)
		{
			FMurimHeroCameraOptions Options;
			Options.bLeftShoulder = Case >= 4;
			Set.Camera->SetOptions(Options);
			Set.Place(FVector((Case & 1) ? Corner : -Corner, (Case & 2) ? Corner : -Corner, 0.0), 0.0);
			Set.Settle(0.5);
			for (const double Way : {1.0, -1.0})
			{
				for (int32 Frame = 0; Frame < 240; ++Frame)
				{
					Set.Step(Way * 1.5);
					bHeadLost |= !Set.IsHeadOrFadeValid();
				}
			}
		}
		const FString Name = FString::Printf(TEXT("T-ENG-42 %.0f cm room: "), Size);
		TestTrue(Name + FString::Printf(TEXT("the lens moves %.2f cm in a frame at most"), Set.WorstMoveCm),
		         Set.WorstMoveCm <= LongestMoveCm);
		TestFalse(Name + TEXT("the head or its fade stays valid"), bHeadLost);
		TestFalse(Name + TEXT("no wall in the picture's corner"), Set.bWentThroughWall);
		TestFalse(Name + TEXT("never inside the head"), Set.bSawInsideHead);
	}
	return !HasAnyErrors();
}

namespace MurimHeroCameraRuntimeTest
{
/** A walk given as places over time. No follower steers it, so every frame rate walks the very same way. */
struct FFixedWalk
{
	const TCHAR* Name;
	bool bMeetsWalls; // The view has to be pulled in somewhere, or the comparison would prove nothing
	TFunction<void(FSet&)> Build;
	TFunction<FVector(double)> FeetAt;
	TFunction<double(double)> YawAt;
};

/** Room for her body, 34 cm round, at waist height. A walk that brushes a wall would test nothing real. */
bool HasRoomForBody(const UWorld* World, const FVector& Feet)
{
	return !IsSolidWithin(World, Feet + FVector(0.0, 0.0, 100.0), 34.0f);
}

struct FLensTrack
{
	TArray<FMurimHeroCameraPose> Poses; // One for each thirtieth of a second
	int32 PulledIn = 0;
	bool bBrushed = false;
};

FLensTrack WalkAt(const FFixedWalk& Walk, int32 Fps, double Seconds, double StartSec)
{
	FLensTrack Track;
	FSet Set;
	if (!Set.Init())
	{
		return Track;
	}
	Walk.Build(Set);
	Set.Place(Walk.FeetAt(StartSec), Walk.YawAt(StartSec));
	const double Dt = 1.0 / Fps;
	for (int32 Frame = 1; Frame <= FMath::RoundToInt32(Seconds * Fps); ++Frame)
	{
		const double Now = StartSec + Frame * Dt;
		Set.MoveBody(Walk.FeetAt(Now));
		Track.bBrushed |= !HasRoomForBody(Set.Scope.World, Set.Feet);
		const FMurimHeroCameraPose& Pose = Set.Step(Walk.YawAt(Now) - Walk.YawAt(Now - Dt), Dt);
		if (Frame % (Fps / 30) == 0)
		{
			Track.Poses.Add(Pose);
			Track.PulledIn += Pose.bPulledIn ? 1 : 0;
		}
	}
	return Track;
}

TArray<FFixedWalk> FixedWalks()
{
	const auto Ahead = [](double) { return 0.0; };
	const auto Across = [](double T) { return FVector(0.0, -300.0 + 380.0 * T, 0.0); };
	const auto Along = [](double T) { return FVector(-700.0 + 380.0 * T, 0.0, 0.0); };
	const auto Gate = [](FSet& Set)
	{
		Set.Box(FVector(0.0, 280.0, 150.0), FVector(20.0, 200.0, 150.0));
		Set.Box(FVector(0.0, -280.0, 150.0), FVector(20.0, 200.0, 150.0));
	};
	return {
	    {TEXT("past a wall's end"), true,
	     [](FSet& Set) { Set.Box(FVector(-250.0, 250.0, 150.0), FVector(10.0, 250.0, 150.0)); }, Across, Ahead},
	    {TEXT("past a house post"), true,
	     [](FSet& Set) { Set.Box(FVector(-200.0, 150.0, 150.0), FVector(12.0, 12.0, 150.0)); }, Across, Ahead},
	    {TEXT("past a street lamp"), false,
	     [](FSet& Set) { AddCityPiece(Set.Scope.World, TEXT("Street/SM_Lamp_Post")); },
	     [](double T) { return FVector(200.0, -300.0 + 380.0 * T, 0.0); }, Ahead},
	    {TEXT("through a doorway"), false, Gate, Along, Ahead},
	    {TEXT("through a doorway, looking about"), true, Gate,
	     [](double T) { return FVector(-700.0 + 380.0 * T, 20.0 * FMath::Sin(T), 0.0); },
	     [](double T) { return 35.0 * FMath::Sin(1.7 * T); }},
	    {TEXT("along a slanting wall"), true,
	     [](FSet& Set) { Set.Box(FVector(0.0, 330.0, 150.0), FVector(1200.0, 15.0, 150.0), 20.0); }, Along, Ahead},
	    {TEXT("back to a wall, turning"), true,
	     [](FSet& Set)
	     {
		     Set.Box(FVector(-190.0, 0.0, 150.0), FVector(20.0, 600.0, 150.0));
		     Set.Box(FVector(0.0, -250.0, 150.0), FVector(600.0, 20.0, 150.0));
	     },
	     [](double) { return FVector::ZeroVector; }, [](double T) { return 90.0 * T; }},
	};
}
} // namespace MurimHeroCameraRuntimeTest

// T-ENG-42: "The path of the camera matches within 2 cm at all three time steps" (docs/camera-baseline.md, Checks),
// here where walls pull the view in. Three starts for each walk, so that the walls fall at different points of a frame.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraSamePathT42Test, "Murim.Runtime.HeroCamera.T_ENG_42_SamePathPastWalls",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraSamePathT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	for (const FFixedWalk& Walk : FixedWalks())
	{
		double WorstLens = 0.0;
		double WorstDistance = 0.0;
		int32 PulledIn = 0;
		for (const double StartSec : {0.0, 0.0137})
		{
			const FLensTrack Fine = WalkAt(Walk, 120, 3.0, StartSec);
			PulledIn += Fine.PulledIn;
			TestFalse(FString::Printf(TEXT("T-ENG-42 her body has room %s"), Walk.Name), Fine.bBrushed);
			for (const int32 Fps : {30, 60})
			{
				const FLensTrack Coarse = WalkAt(Walk, Fps, 3.0, StartSec);
				if (!TestEqual(TEXT("T-ENG-42 moments compared"), Coarse.Poses.Num(), 90) || Fine.Poses.Num() != 90)
				{
					return false;
				}
				for (int32 Index = 0; Index < Fine.Poses.Num(); ++Index)
				{
					const FMurimHeroCameraPose& A = Fine.Poses[Index];
					const FMurimHeroCameraPose& B = Coarse.Poses[Index];
					WorstLens = FMath::Max(WorstLens, FVector::Dist(Vec(A.LensCm), Vec(B.LensCm)));
					WorstDistance = FMath::Max(WorstDistance, FMath::Abs(A.DistanceCm - B.DistanceCm));
				}
			}
		}
		AddInfo(FString::Printf(TEXT("T-ENG-42 %s: lens within %.3f cm, distance within %.3f cm, pulled in %d of 360"),
		                        Walk.Name, WorstLens, WorstDistance, PulledIn));
		TestTrue(FString::Printf(TEXT("T-ENG-42 same path %s, %.2f cm apart at most"), Walk.Name, WorstLens),
		         WorstLens <= 2.0);
		TestTrue(FString::Printf(TEXT("T-ENG-42 same distance %s, %.2f cm apart at most"), Walk.Name, WorstDistance),
		         WorstDistance <= 2.0);
		TestEqual(FString::Printf(TEXT("T-ENG-42 pulled in %s"), Walk.Name), PulledIn > 0, Walk.bMeetsWalls);
	}
	return !HasAnyErrors();
}

namespace MurimHeroCameraRuntimeTest
{
constexpr float PictureCornerCm = 13.0f; // At 75 degrees. The playtest measures lensIn with the same ball

struct FLensRoom
{
	int32 PulledIn = 0;
	bool bBrushed = false;
	int32 TooNear = 0;      // Frames with something solid nearer to the lens than the picture's corner
	int32 PlainTooNear = 0; // The same if a single sweep past clutter had the last word, as it did at first
	FString First;
	FString PlainFirst;
};

bool IsPictureCut(const UWorld* World, const FVector& Lens)
{
	return IsSolidWithin(World, Lens, PictureCornerCm);
}

/** Where one 18 cm sweep, blind to clutter, would leave the lens on this frame's way. */
FVector PlainLens(const UWorld* World, const FMurimHeroCameraPose& Pose)
{
	const FVector Follow = Vec(Pose.FollowPointCm);
	const FVector Whole = (Vec(Pose.LensCm) - Follow) * Pose.WantedDistanceCm / FMath::Max(1.0, Pose.DistanceCm);
	TArray<FHitResult> Found;
	World->SweepMultiByObjectType(Found, Follow, Follow + Whole, FQuat::Identity,
	                              FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(18.0f));
	double Clear = Whole.Size();
	for (const FHitResult& Hit : Found)
	{
		const EMurimHeroSurface Surface = FMurimHeroSurface::Classify(Hit.GetComponent());
		const bool bClutter = Surface == EMurimHeroSurface::Furniture || Surface == EMurimHeroSurface::Foliage;
		Clear = bClutter ? Clear : FMath::Min(Clear, static_cast<double>(Hit.Distance));
	}
	return Follow + Whole.GetSafeNormal() * Clear;
}

FLensRoom MeasureLensRoom(const FFixedWalk& Walk, int32 Fps, double Seconds)
{
	FLensRoom Room;
	FSet Set;
	if (!Set.Init())
	{
		return Room;
	}
	Walk.Build(Set);
	const UWorld* World = Set.Scope.World;
	Set.Place(Walk.FeetAt(0.0), Walk.YawAt(0.0));
	for (int32 Frame = 1; Frame <= FMath::RoundToInt32(Seconds * Fps); ++Frame)
	{
		Set.MoveBody(Walk.FeetAt(static_cast<double>(Frame) / Fps));
		Room.bBrushed |= !HasRoomForBody(World, Set.Feet);
		const FMurimHeroCameraPose& Pose = Set.Step(0.0, 1.0 / Fps);
		Room.PulledIn += Pose.bPulledIn ? 1 : 0;
		// The component's own place, which is what is drawn
		if (IsPictureCut(World, Set.Camera->GetComponentLocation()) && ++Room.TooNear == 1)
		{
			Room.First = DescribeWay(World, Pose, Set.Feet);
		}
		if (IsPictureCut(World, PlainLens(World, Pose)) && ++Room.PlainTooNear == 1)
		{
			Room.PlainFirst = DescribeWay(World, Pose, Set.Feet);
		}
	}
	return Room;
}

} // namespace MurimHeroCameraRuntimeTest

// T-ENG-42: "The corner of the picture sits 13 cm from the lens at 75 degrees, so a wall could cut into view" (after
// docs/camera-baseline.md, Walls rule 5). Walls come first and at once. Clutter has its own test below.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraLensRoomT42Test,
                                 "Murim.Runtime.HeroCamera.T_ENG_42_NothingCutsThePicture",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraLensRoomT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	const auto Along = [](double T) { return FVector(-700.0 + 380.0 * T, 0.0, 0.0); };
	const auto Ahead = [](double) { return 0.0; };
	// The stretch of PT-46 where the screen wall came within 13 cm: along it at a jog, the view held across it
	const auto PastScreen = [](double T)
	{ return FMath::Lerp(FVector(3709.0, 1334.0, 933.0), FVector(4908.0, -487.0, 1000.0), T / 5.74); };
	const FFixedWalk Walls[] = {
	    {TEXT("the real slip screen"), true, [](FSet& Set)
	     { AddCityPiece(Set.Scope.World, TEXT("Walls/SM_SlipScreen")); }, PastScreen, [](double) { return 71.59; }},
	    {TEXT("the slip screen as a batch"), true, [](FSet& Set)
	     { AddCityBatch(Set.Scope.World, TEXT("Walls/SM_SlipScreen")); }, PastScreen, [](double) { return 71.59; }},
	    {TEXT("the slip screen, weaving as the route follower does"), true,
	     [](FSet& Set) { AddCityBatch(Set.Scope.World, TEXT("Walls/SM_SlipScreen")); }, [PastScreen](double T)
	     { return PastScreen(T) + FVector(0.835, 0.55, 0.0) * 45.0 * FMath::Sin(UE_DOUBLE_TWO_PI * T / 0.97); },
	     [](double) { return 71.59; }},
	    {TEXT("the slip screen's far length, where the longest stretch was"), true,
	     [](FSet& Set) { AddCityBatch(Set.Scope.World, TEXT("Walls/SM_SlipScreen")); }, [](double T)
	     { return FVector(4892.0 + 30.0 * FMath::Sin(UE_DOUBLE_TWO_PI * T / 0.97), -1050.0 - 130.0 * T, 1000.0); },
	     [](double) { return 71.59; }},
	    {TEXT("a slanted wall"), true,
	     [](FSet& Set) { Set.Box(FVector(0.0, 330.0, 150.0), FVector(1200.0, 15.0, 150.0), 20.0); }, Along, Ahead},
	    {TEXT("a thin slanted screen"), true,
	     [](FSet& Set) { Set.Box(FVector(0.0, 300.0, 150.0), FVector(1200.0, 2.0, 150.0), 20.0); }, Along, Ahead}};
	for (int32 WalkIdx = 0; WalkIdx < UE_ARRAY_COUNT(Walls); ++WalkIdx)
	{
		const FFixedWalk& Walk = Walls[WalkIdx];
		const bool bAllRates = WalkIdx == 0 || WalkIdx == 2 || WalkIdx == 4;
		for (const int32 Fps : {30, 60, 120})
		{
			if (!bAllRates && Fps != 60)
			{
				continue;
			}
			const FLensRoom Room = MeasureLensRoom(Walk, Fps, 5.7);
			const FString Name = FString::Printf(TEXT("T-ENG-42 %s at %d fps: "), Walk.Name, Fps);
			TestFalse(Name + TEXT("her body has room"), Room.bBrushed);
			TestTrue(Name + TEXT("the view is held back"), Room.PulledIn > 0);
			AddInfo(Name +
			        FString::Printf(TEXT("too near on %d frames, by a plain sweep on %d"), Room.TooNear,
			                        Room.PlainTooNear) +
			        Room.PlainFirst);
			TestTrue(Name + FString::Printf(TEXT("nothing cuts the picture, %d frames"), Room.TooNear) + Room.First,
			         Room.TooNear == 0);
		}
	}
	return !HasAnyErrors();
}

namespace MurimHeroCameraRuntimeTest
{
/** Where she stands when a view at full distance puts its lens over this place. */
FVector FeetForLensAt(const FVector& Target, double YawDeg)
{
	return Target + FRotator(0.0, YawDeg, 0.0).RotateVector(FVector(350.0, -75.0, 0.0));
}

/** The most that the distance leaves 350 cm while the lens crosses the piece, over all speeds, ways and frame rates. */
double WorstPushWhileCrossing(FSet& Set, const FVector& Target)
{
	const FVector Ways[] = {FVector::ForwardVector, FVector::BackwardVector, FVector::RightVector, FVector::LeftVector};
	const double Speeds[] = {140.0, 380.0, 590.0};
	const int32 Rates[] = {30, 60, 120};
	double Worst = 0.0;
	for (int32 WayIdx = 0; WayIdx < UE_ARRAY_COUNT(Ways); ++WayIdx)
	{
		const FVector& Way = Ways[WayIdx];
		const double Speed = Speeds[WayIdx % UE_ARRAY_COUNT(Speeds)];
		const int32 Fps = Rates[WayIdx % UE_ARRAY_COUNT(Rates)];
		for (const int32 Pass : {0, 1})
		{
			const double RunSpeed = Pass == 0 ? Speed : 380.0;
			const int32 RunFps = Pass == 0 ? Fps : 60;
			if (Pass == 1 && RunSpeed == Speed && RunFps == Fps)
			{
				continue;
			}
			const FVector Middle = FeetForLensAt(Target, 0.0);
			Set.Place(Middle - Way * 300.0, 0.0);
			for (int32 Frame = 1; Frame * RunSpeed / RunFps <= 600.0; ++Frame)
			{
				Set.MoveBody(Middle + Way * (Frame * RunSpeed / RunFps - 300.0));
				Worst = FMath::Max(Worst, FMath::Abs(Set.Step(0.0, 1.0 / RunFps).DistanceCm - 350.0));
			}
		}
	}
	return Worst;
}

struct FRestInClutter
{
	double ClearAfterSec = -1.0;
	double LargestStepCm = 0.0; // Of the lens in one frame, once she has stopped
	double RestsAtCm = 0.0;
	double MovedCm = 0.0;
	double BackAtCm = 0.0; // A second after she has moved on
};

/** Jogs up, stops so that the lens is in the middle of the piece, waits, and moves on. */
FRestInClutter StopInClutter(FSet& Set, const FVector& Target, double YawDeg, int32 Fps)
{
	FRestInClutter Rest;
	const FVector Stop = FeetForLensAt(Target, YawDeg);
	const FVector Way = FRotator(0.0, YawDeg, 0.0).Vector();
	Set.Place(Stop - Way * 300.0, YawDeg);
	for (int32 Frame = 1; Frame * 380.0 / Fps < 300.0; ++Frame)
	{
		Set.MoveBody(Stop + Way * (Frame * 380.0 / Fps - 300.0));
		Set.Step(0.0, 1.0 / Fps);
	}
	Set.MoveBody(Stop);
	Set.Step(0.0, 1.0 / Fps);
	for (int32 Frame = 1; Frame <= 2 * Fps; ++Frame)
	{
		const FVector Before = Set.Camera->GetComponentLocation();
		Set.Step(0.0, 1.0 / Fps);
		Rest.LargestStepCm = FMath::Max(Rest.LargestStepCm, FVector::Dist(Before, Set.Camera->GetComponentLocation()));
		const bool bCut = IsDrawnWithin(Set.Scope.World, Set.Camera->GetComponentLocation(), PictureCornerCm);
		Rest.MovedCm = FMath::Max(Rest.MovedCm, FMath::Abs(Set.Camera->GetPose().NudgeCm));
		Rest.ClearAfterSec =
		    bCut ? -1.0 : (Rest.ClearAfterSec < 0.0 ? static_cast<double>(Frame) / Fps : Rest.ClearAfterSec);
	}
	Rest.RestsAtCm = Set.Camera->GetPose().DistanceCm;
	for (int32 Frame = 1; Frame <= Fps; ++Frame)
	{
		Set.MoveBody(Stop + Way * (Frame * 380.0 / Fps));
		Set.Step(0.0, 1.0 / Fps);
	}
	Rest.BackAtCm = Set.Camera->GetPose().DistanceCm;
	return Rest;
}

/** The distance on every frame while a wall that held the lens ends, with or without a lamp post on the way back out.
 */
TArray<double> WayBackOut(bool bLamp)
{
	TArray<double> Distances;
	FSet Set;
	if (!Set.Init())
	{
		return Distances;
	}
	if (bLamp)
	{
		AddCityPiece(Set.Scope.World, TEXT("Street/SM_Lamp_Post"));
	}
	Set.Box(FVector(100.0, -350.0, 150.0), FVector(10.0, 250.0, 150.0));
	Set.Place(FVector(250.0, -600.0, 0.0), 0.0);
	for (int32 Frame = 1; Frame <= 340; ++Frame)
	{
		Set.MoveBody(FVector(250.0, -600.0 + 140.0 * Frame * Frame60, 0.0));
		Distances.Add(Set.Step().DistanceCm);
	}
	return Distances;
}
} // namespace MurimHeroCameraRuntimeTest

// T-ENG-46: "Let posts and stools fade or pass" (docs/camera-baseline.md, Walls rule 6) and "Small clutter does not
// push the view" (F-10). A lens on the move crosses clutter as if it were not there. Only one at rest in it glides out.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraClutterPassesT46Test,
                                 "Murim.Runtime.HeroCamera.T_ENG_46_ClutterNeverPushes",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraClutterPassesT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	// Places at lens height that lie right at something drawn
	const TPair<const TCHAR*, FVector> Pieces[] = {{TEXT("Street/SM_Lamp_Post"), FVector(-10.0, 0.0, 0.0)},
	                                               {TEXT("Works/SM_LandingLamp"), FVector(-10.0, 0.0, 0.0)},
	                                               {TEXT("Street/SM_Net_Stand"), FVector(-140.0, -10.0, 0.0)},
	                                               {TEXT("Plants/SM_Tree_Street_B"), FVector(-10.0, 0.0, 0.0)}};
	for (int32 EntryIdx = 0; EntryIdx < UE_ARRAY_COUNT(Pieces); ++EntryIdx)
	{
		const TPair<const TCHAR*, FVector>& Entry = Pieces[EntryIdx];
		const TCHAR* Piece = Entry.Key;
		const FVector Target = Entry.Value;
		FSet Set;
		const UStaticMeshComponent* Placed = Set.Init() ? AddCityPiece(Set.Scope.World, Piece) : nullptr;
		if (!TestNotNull(Piece, Placed))
		{
			return false;
		}
		TestTrue(FString::Printf(TEXT("T-ENG-46 %s really is where the lens crosses"), Piece),
		         IsDrawnWithin(Set.Scope.World, Target + FVector(0.0, 0.0, 158.3), PictureCornerCm));
		const double Push = WorstPushWhileCrossing(Set, Target);
		TestTrue(FString::Printf(TEXT("T-ENG-46 crossing %s moves the distance by %.2f cm"), Piece, Push), Push < 1.0);

		for (const int32 Fps : {30, 60, 120})
		{
			if (EntryIdx >= 2 && Fps != 60)
			{
				continue;
			}
			const FRestInClutter Rest = StopInClutter(Set, Target, 0.0, Fps);
			const FString Name = FString::Printf(TEXT("T-ENG-46 at rest in %s at %d fps: "), Piece, Fps);
			TestTrue(Name + FString::Printf(TEXT("clear after %.2f s, at %.0f cm"), Rest.ClearAfterSec, Rest.RestsAtCm),
			         Rest.ClearAfterSec > 0.2 && Rest.ClearAfterSec <= 0.6 + 1e-6);
			TestTrue(Name + FString::Printf(TEXT("moved by %.0f cm"), Rest.MovedCm),
			         Rest.MovedCm > 0.0 && Rest.MovedCm <= FMurimHeroCameraModel::MostNudgeCm + 0.01);
			TestTrue(Name + FString::Printf(TEXT("%.1f cm in a frame at most"), Rest.LargestStepCm),
			         Rest.LargestStepCm <= LongestMoveCm);
			TestTrue(Name + FString::Printf(TEXT("back at %.1f cm once she moves on"), Rest.BackAtCm),
			         FMath::IsNearlyEqual(Rest.BackAtCm, 350.0, 0.5));
		}
	}

	const TArray<double> Without = WayBackOut(false);
	const TArray<double> With = WayBackOut(true);
	double Apart = 0.0;
	double Nearest = 1000.0;
	for (int32 Index = 0; Index < FMath::Min(With.Num(), Without.Num()); ++Index)
	{
		Apart = FMath::Max(Apart, FMath::Abs(With[Index] - Without[Index]));
		Nearest = FMath::Min(Nearest, Without[Index]);
	}
	TestTrue(TEXT("T-ENG-46 the wall held the view and let it go"),
	         Without.Num() > 0 && Nearest < 250.0 && FMath::IsNearlyEqual(Without.Last(), 350.0, 0.5));
	TestTrue(FString::Printf(TEXT("T-ENG-46 a post does not delay the way back out, %.2f cm"), Apart), Apart < 1.0);
	return !HasAnyErrors();
}

// T-ENG-42: The eight places in the city where the lens came within 13 cm of the slip screen's hull (PT-46, 693e9d1e).
// The probe had asked the drawn face, which stands 5 cm behind the hull. Then a jog past two seams of the wall.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraSlipScreenT42Test, "Murim.Runtime.HeroCamera.T_ENG_42_SlipScreenSeams",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraSlipScreenT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	FSet Set;
	if (!TestTrue(TEXT("T-ENG-42 hero and camera"), Set.Init()))
	{
		return false;
	}
	AddCityBatch(Set.Scope.World, TEXT("Walls/SM_SlipScreen"));
	const struct
	{
		FVector Lens;
		double YawDeg;
		double Share; // Of the whole way to the lens that was in use there
	} Places[] = {{FVector(3804.9, 822.1, 1093.0), 71.6, 0.72}, {FVector(4744.3, -1858.3, 1158.3), 71.6, 0.95},
	              {FVector(4012.4, 510.6, 1101.4), 71.6, 0.72}, {FVector(4219.7, 199.7, 1116.0), 71.6, 0.72},
	              {FVector(4205.8, 220.5, 1118.8), 90.0, 0.72}, {FVector(4061.1, 437.6, 1108.8), 90.0, 0.72},
	              {FVector(3920.5, 647.8, 1098.8), 90.0, 0.72}, {FVector(3785.3, 851.5, 1098.4), 90.0, 0.72}};
	for (const auto& Place : Places)
	{
		const FVector Way = FRotator(0.0, Place.YawDeg, 0.0).RotateVector(FVector(-350.0, 20.0, 0.0)) * Place.Share;
		const FVector Feet(Place.Lens.X - Way.X, Place.Lens.Y - Way.Y, Place.Lens.Z - 140.0 - 18.3 * Place.Share);
		Set.Place(Feet, Place.YawDeg);
		Set.Settle(1.0);
		const FVector Lens = Set.Camera->GetComponentLocation();
		const FString Name = FString::Printf(TEXT("T-ENG-42 near %s: "), *Place.Lens.ToCompactString());
		TestTrue(Name + TEXT("the logged place itself is too near"), IsPictureCut(Set.Scope.World, Place.Lens));
		TestTrue(Name + FString::Printf(TEXT("the lens is %.0f cm from it"), FVector::Dist(Lens, Place.Lens)),
		         FVector::Dist(Lens, Place.Lens) < 60.0);
		TestFalse(Name + TEXT("nothing within 13 cm"), IsPictureCut(Set.Scope.World, Lens));
	}

	const FVector From(3709.0, 1334.0, 933.0);
	const FVector To(4908.0, -487.0, 1000.0);
	const auto FeetAt = [&](double T) { return FMath::Lerp(From, To, (0.5 + T) / 5.74); };
	Set.Place(FeetAt(0.0), 71.59);
	Set.Settle(1.0);
	double Jerk = 0.0;
	int32 Cut = 0;
	int32 Held = 0;
	for (int32 Frame = 1; Frame <= 180; ++Frame)
	{
		const double Before = Set.Camera->GetPose().DistanceCm;
		Set.MoveBody(FeetAt(Frame * Frame60));
		const FMurimHeroCameraPose& Pose = Set.Step();
		Jerk = FMath::Max(Jerk, FMath::Abs(Pose.DistanceCm - Before));
		Held += Pose.bPulledIn ? 1 : 0;
		Cut += IsPictureCut(Set.Scope.World, Set.Camera->GetComponentLocation()) ? 1 : 0;
	}
	TestEqual(TEXT("T-ENG-42 held by the wall all the way"), Held, 180);
	TestEqual(TEXT("T-ENG-42 frames with the wall within 13 cm"), Cut, 0);
	TestTrue(FString::Printf(TEXT("T-ENG-42 smooth past the seams, %.2f cm in a frame at most"), Jerk), Jerk < 1.0);
	return !HasAnyErrors();
}

// T-ENG-46: A market stall is mostly air. A lens at rest in the middle of it stays, one right at its post moves a
// little, and a quick turn toward a wall 110 cm to her left never sends the lens past her or into the wall.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraStallT46Test, "Murim.Runtime.HeroCamera.T_ENG_46_RestInStallThenTurn",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraStallT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	const FVector Middle = FVector::ZeroVector;
	const FVector Post(-110.0, -60.0, 0.0);
	for (const FVector& Target : {Middle, Post})
	{
		const bool bAtPost = Target == Post;
		const FVector Feet = FeetForLensAt(Target, 0.0);
		FSet Set;
		if (!TestTrue(TEXT("T-ENG-46 stall"),
		              Set.Init() && AddCityPiece(Set.Scope.World, TEXT("Street/SM_Stall_Flax")) != nullptr))
		{
			return false;
		}
		TestEqual(TEXT("T-ENG-46 something is drawn right at the lens"),
		          IsDrawnWithin(Set.Scope.World, Target + FVector(0.0, 0.0, 158.3), PictureCornerCm), bAtPost);
		Set.Box(FVector(Feet.X, Feet.Y - 120.0, 150.0), FVector(2000.0, 10.0, 150.0)); // Its face 110 cm to her left
		for (const double TurnSec : {0.15, 0.3})
		{
			for (const int32 Fps : {30, 60, 120})
			{
				const FString Name =
				    FString::Printf(TEXT("T-ENG-46 %s, 90 degrees in %.2f s at %d fps: "),
				                    bAtPost ? TEXT("at the stall's post") : TEXT("in the open stall"), TurnSec, Fps);
				Set.Place(Feet, 0.0);
				Set.Settle(1.5);
				const double Moved = FMath::Abs(Set.Camera->GetPose().NudgeCm);
				TestTrue(Name + FString::Printf(TEXT("moved by %.0f cm at rest"), Moved),
				         bAtPost ? Moved > 0.0 && Moved <= FMurimHeroCameraModel::MostNudgeCm + 0.01 : Moved == 0.0);
				double NearestShare = 1e6;
				double WallGap = 1e6;
				double Turned = 0.0;
				for (int32 Frame = 1; Frame <= Fps; ++Frame)
				{
					const double Turn = FMath::Min(90.0 / (TurnSec * Fps), 90.0 - Turned);
					Turned += Turn;
					const FMurimHeroCameraPose& Pose = Set.Step(Turn, 1.0 / Fps);
					const FVector Ahead = FRotator(0.0, Pose.YawDeg, 0.0).Vector();
					const double Behind = (Feet - Vec(Pose.LensCm)) | Ahead;
					const double WallBehind = (Feet - Vec(Pose.WallLensCm)) | Ahead;
					NearestShare = FMath::Min(NearestShare, Behind / FMath::Min(150.0, WallBehind));
					WallGap = FMath::Min(WallGap, Pose.LensCm.Y - (Feet.Y - 110.0));
				}
				TestTrue(Name + FString::Printf(TEXT("never past her, share %.2f"), NearestShare),
				         NearestShare >= 0.99);
				TestTrue(Name + FString::Printf(TEXT("%.1f cm from the wall at least"), WallGap), WallGap >= 17.0);
			}
		}
	}
	return !HasAnyErrors();
}

// T-ENG-46: The frame of a canopy bed is clutter, though its hull is a closed block of two metres. The view passes
// through its middle and past its posts.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraBedT46Test, "Murim.Runtime.HeroCamera.T_ENG_46_ThroughOpenFrame",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraBedT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	FSet Set;
	if (!TestTrue(TEXT("T-ENG-46 bed"),
	              Set.Init() && AddCityPiece(Set.Scope.World, TEXT("Furniture/SM_Bed_Canopy")) != nullptr))
	{
		return false;
	}
	for (const double Aside : {0.0, 50.0, 90.0})
	{
		Set.Place(FVector(37.5 + Aside, 188.0, 0.0), 90.0); // Before its broad side, with her back to it
		TestFalse(FString::Printf(TEXT("T-ENG-46 %.0f cm aside, held back at %.0f cm"), Aside,
		                          Set.Camera->GetPose().DistanceCm),
		          Set.Camera->GetPose().bPulledIn);
	}
	return !HasAnyErrors();
}

// T-ENG-42: The corner of a 3 m room in the city (D3-33, PT-49 corner 2) with its own house and racks. An open rack
// stands at the wall behind her. The view looks through it, so she stays visible, and it stands still.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraRackT42Test, "Murim.Runtime.HeroCamera.T_ENG_42_CornerWithOpenRack",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraRackT42Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	const struct
	{
		const TCHAR* Name;
		FVector At;
		double YawDeg;
	} Pieces[] = {{TEXT("Houses/SM_House_D3_33"), FVector(-14270.0, -19947.0, 838.3), -10.54},
	              {TEXT("Furniture/SM_Shelf_Heavy"), FVector(-14552.3, -20226.58, 838.3), -100.54},
	              {TEXT("Furniture/SM_Shelf_Heavy"), FVector(-14635.09, -20169.66, 838.3), 79.46}};
	FSet Set;
	if (!TestTrue(TEXT("T-ENG-42 hero and camera"), Set.Init()))
	{
		return false;
	}
	TArray<const UPrimitiveComponent*> Racks;
	for (const auto& Piece : Pieces)
	{
		const UStaticMeshComponent* Placed =
		    AddCityPiece(Set.Scope.World, Piece.Name, FTransform(FRotator(0.0, Piece.YawDeg, 0.0), Piece.At));
		if (!TestNotNull(Piece.Name, Placed))
		{
			return false;
		}
		if (FMurimHeroSurface::Classify(Placed) == EMurimHeroSurface::Furniture)
		{
			Racks.Add(Placed);
		}
	}
	AMurimInteriorShelterVolume* Dry = Set.Scope.World->SpawnActor<AMurimInteriorShelterVolume>();
	Dry->ConfigureShelterBox(TEXT("TestHouse"), FVector(-14720.0, -20210.0, 990.0), FVector(400.0, 400.0, 160.0));
	const FVector Mark(-14724.9, -20214.8, 838.3); // Where the check starts. She stands a little in front of it
	const FVector Ahead = FRotator(0.0, 150.2, 0.0).Vector();
	for (const double ForwardCm : {10.0, 20.0, 40.0})
	{
		Set.Place(Mark + Ahead * ForwardCm, 150.2);
		Set.Settle(1.0);
		double Low = 1e6;
		double High = 0.0;
		double Faintest = 1.0;
		bool bInBoard = false;
		for (int32 Frame = 0; Frame < 300; ++Frame)
		{
			const FMurimHeroCameraPose& Pose = Set.Step();
			Low = FMath::Min(Low, Pose.DistanceCm);
			High = FMath::Max(High, Pose.DistanceCm);
			Faintest = FMath::Min(Faintest, Pose.HeroOpacity);
			TArray<FOverlapResult> Touched;
			Set.Scope.World->OverlapMultiByObjectType(
			    Touched, Vec(Pose.LensCm), FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic),
			    FCollisionShape::MakeSphere(4.0f), FCollisionQueryParams(SCENE_QUERY_STAT(MurimHeroCameraTest), true));
			bInBoard |= Touched.ContainsByPredicate([&Racks](const FOverlapResult& One)
			                                        { return Racks.Contains(One.GetComponent()); });
		}
		const FString Name =
		    FString::Printf(TEXT("T-ENG-42 %.0f cm before the mark, lens at %.0f cm: "), ForwardCm, High);
		TestTrue(Name + FString::Printf(TEXT("opacity %.2f"), Faintest), Faintest > 0.5);
		TestTrue(Name + FString::Printf(TEXT("moves %.1f cm in 5 s"), High - Low), High - Low < 1.0);
		TestFalse(Name + TEXT("the lens is in a board"), bInBoard);
	}
	return !HasAnyErrors();
}

namespace MurimHeroCameraRuntimeTest
{
struct FWalkPast
{
	double AtRestCm = 0.0;   // Distance before the first step
	double RestMoveCm = 0.0; // The move out of clutter in it
	double NearestCm = 1e6;
	double LaterCm = 1e6; // Nearest once the rest is 0.7 s behind her
	double GrowsCm = 0.0; // Largest growth of that move in one frame of walking. The baseline allows none
	double StepCm = 0.0;
};
} // namespace MurimHeroCameraRuntimeTest

// T-ENG-44: Standing and walking beside a shelf and a cabinet that touch her, on the shoulder side and on the other.
// The lens sweep and the side measure see the same pieces, so the view slides in beside her once and then stands still.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraBesideShelfT44Test,
                                 "Murim.Runtime.HeroCamera.T_ENG_44_BesideFurniture", MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraBesideShelfT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	for (const TCHAR* Name :
	     {TEXT("Furniture/SM_Shelf_Tall"), TEXT("Furniture/SM_Shelf_Books"), TEXT("Furniture/SM_Cabinet_Tall")})
	{
		FSet Set;
		const UStaticMeshComponent* Piece = Set.Init() ? AddCityPiece(Set.Scope.World, Name) : nullptr;
		if (!TestNotNull(Name, Piece))
		{
			return false;
		}
		AMurimInteriorShelterVolume* Dry = Set.Scope.World->SpawnActor<AMurimInteriorShelterVolume>();
		Dry->ConfigureShelterBox(TEXT("TestShop"), FVector(0.0, 0.0, 150.0), FVector(900.0, 900.0, 160.0));
		const FBox Bounds = Piece->Bounds.GetBox();
		for (const double Side : {1.0, -1.0}) // The piece on her right, where the lens is, or on her left
		{
			const auto FeetAt = [&](double PastHerCm, double GapCm)
			{
				return FVector(Bounds.Max.X - PastHerCm,
				               Side > 0.0 ? Bounds.Min.Y - 34.5 - GapCm : Bounds.Max.Y + 34.5 + GapCm, 0.0);
			};
			for (const int32 Fps : {30, 60, 120})
			{
				const bool bFullRate = Fps == 60;
				const bool bBoundaryPiece =
				    FString(Name).EndsWith(TEXT("SM_Shelf_Tall")) || FString(Name).EndsWith(TEXT("SM_Cabinet_Tall"));
				if (!bFullRate && !bBoundaryPiece)
				{
					continue;
				}
				double Widest = 0.0;
				double Out = 0.0; // Largest step away from her in one frame
				const double WatchSec = bFullRate ? 1.5 : 1.2;
				for (const double Past : {-20.0, 0.0, 20.0, 40.0, 60.0})
				{
					if (Past == 0.0 || Past == 40.0 || (!bFullRate && Past == 20.0))
					{
						continue;
					}
					for (const double Yaw : {0.0, -10.0 * Side})
					{
						Set.Place(FeetAt(Past, 3.0), Yaw);
						Set.Settle(0.8);
						double Low = 1e6;
						double High = 0.0;
						const int32 WatchFrames = FMath::RoundToInt32(WatchSec * Fps);
						for (int32 Frame = 0; Frame < WatchFrames; ++Frame)
						{
							const double Before = Set.Camera->GetPose().DistanceCm;
							const double Now = Set.Step(0.0, 1.0 / Fps).DistanceCm;
							Low = FMath::Min(Low, Now);
							High = FMath::Max(High, Now);
							Out = FMath::Max(Out, Now - Before);
						}
						Widest = FMath::Max(Widest, High - Low);
					}
				}
				// Backward past it, 40 cm from her middle. From the open, nothing beside her may move the lens at all.
				// From a rest right beside its end, the lens may have glided out of a drawn board. It only comes back
				// from that
				const auto WalkPast = [&](double FromCm)
				{
					FWalkPast Walk;
					Set.Place(FeetAt(FromCm, 5.5), 0.0);
					Set.Settle(1.0);
					Walk.AtRestCm = Set.Camera->GetPose().DistanceCm;
					Walk.RestMoveCm = Set.Camera->GetPose().NudgeCm;
					double Moved = FMath::Abs(Walk.RestMoveCm);
					const int32 WalkFrames = FMath::RoundToInt32(3.0 * Fps);
					for (int32 Frame = 1; Frame <= WalkFrames; ++Frame)
					{
						const FMurimHeroCameraPose Before = Set.Camera->GetPose();
						Set.MoveBody(FeetAt(FromCm + 140.0 * Frame / Fps, 5.5));
						const FMurimHeroCameraPose& Pose = Set.Step(0.0, 1.0 / Fps);
						Walk.NearestCm = FMath::Min(Walk.NearestCm, Pose.DistanceCm);
						Walk.LaterCm = Frame > 0.7 * Fps ? FMath::Min(Walk.LaterCm, Pose.DistanceCm) : Walk.LaterCm;
						Walk.GrowsCm = FMath::Max(Walk.GrowsCm, FMath::Abs(Pose.NudgeCm) - Moved);
						Moved = FMath::Abs(Pose.NudgeCm);
						const bool bPulling = Pose.DistanceCm < Before.DistanceCm - 0.01;
						const double Step = FVector::Dist(Vec(Before.LensCm), Vec(Pose.LensCm));
						Walk.StepCm = bPulling ? Walk.StepCm : FMath::Max(Walk.StepCm, Step);
					}
					return Walk;
				};
				const FWalkPast Open = WalkPast(-320.0);
				const FWalkPast Rested = WalkPast(-250.0);
				const double Step = FMath::Max3(Open.StepCm, Rested.StepCm, Out);
				const FString Where = FString::Printf(TEXT("T-ENG-44 %s on her %s at %d fps: "), Name,
				                                      Side > 0.0 ? TEXT("right") : TEXT("left"), Fps);
				TestTrue(Where + FString::Printf(TEXT("stands still, %.1f cm at most"), Widest), Widest < 1.0);
				TestTrue(Where + FString::Printf(TEXT("walking past, nearest %.1f cm"), Open.NearestCm),
				         Open.NearestCm > 245.0);
				TestTrue(Where + FString::Printf(TEXT("clutter moves a walking lens by %.2f cm"), Open.GrowsCm),
				         Open.RestMoveCm == 0.0 && Open.GrowsCm <= 0.0 && Rested.GrowsCm <= 0.01);
				TestTrue(Where + FString::Printf(
				                     TEXT("off from a rest at %.1f cm (moved %.0f), nearest %.1f cm, later %.1f cm"),
				                     Rested.AtRestCm, Rested.RestMoveCm, Rested.NearestCm, Rested.LaterCm),
				         Rested.NearestCm > FMath::Min(245.0, Rested.AtRestCm - 0.1) && Rested.LaterCm > 245.0);
				// Only that glide may bring the resting lens nearer, and the open shelf on her right has to cause one
				const bool bGlideDue = Side > 0.0 && FString(Name).EndsWith(TEXT("SM_Shelf_Tall"));
				TestTrue(Where + FString::Printf(TEXT("at rest beside its end, moved by %.0f cm"), Rested.RestMoveCm),
				         Rested.AtRestCm - Rested.RestMoveCm > 245.0 && (!bGlideDue || Rested.RestMoveCm != 0.0) &&
				             FMath::Abs(Rested.RestMoveCm) <= FMurimHeroCameraModel::MostNudgeCm + 0.01);
				TestTrue(Where + FString::Printf(TEXT("steps of %.1f cm at most"), Step),
				         Step <= LongestMoveCm * FMath::Max(1.0, 60.0 / Fps));
			}
		}
	}
	return !HasAnyErrors();
}

// T-ENG-43: Street to room and back, through a 1.6 m doorway, with the hero and the lens on either side of the sill.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraThresholdT43Test, "Murim.Runtime.HeroCamera.T_ENG_43_StreetToRoom",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraThresholdT43Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	FSet Set;
	if (!TestTrue(TEXT("T-ENG-43 hero and camera"), Set.Init()))
	{
		return false;
	}
	Set.Room(600.0, 500.0, 160.0); // The doorway faces the street, toward -X
	Set.Place(FVector(-1000.0, 0.0, 0.0), 0.0);
	Set.Settle();
	TestTrue(TEXT("T-ENG-43 street framing"), FMath::IsNearlyEqual(Set.Camera->GetPose().DistanceCm, 350.0, 0.5));

	double Nearest = 1000.0;
	double WidestInDoor = 0.0;
	const auto Walk = [&](double FromX, double ToX)
	{
		const int32 Frames = FMath::RoundToInt32(FMath::Abs(ToX - FromX) / (380.0 * Frame60));
		for (int32 Frame = 1; Frame <= Frames; ++Frame)
		{
			Set.MoveBody(FVector(FMath::Lerp(FromX, ToX, static_cast<double>(Frame) / Frames), 0.0, 0.0));
			const FMurimHeroCameraPose& Pose = Set.Step();
			Nearest = FMath::Min(Nearest, Pose.DistanceCm);
			if (FMath::Abs(Pose.LensCm.X + 320.0) < WallCm)
			{
				WidestInDoor = FMath::Max(WidestInDoor, FMath::Abs(Pose.LensCm.Y));
			}
		}
	};
	Walk(-1000.0, 150.0);
	Set.Settle();
	const FMurimHeroCameraPose Inside = Set.Camera->GetPose();
	TestTrue(TEXT("T-ENG-43 room framing"), FMath::IsNearlyEqual(Inside.DistanceCm, 250.0, 0.5));
	TestTrue(TEXT("T-ENG-43 room offset"), Inside.SideOffsetCm <= 35.0 + 0.01);
	TestTrue(FString::Printf(TEXT("T-ENG-43 slid in before the jamb came, never nearer than %.0f cm"), Nearest),
	         Nearest > 240.0);
	TestTrue(FString::Printf(TEXT("T-ENG-43 passes the doorway %.0f cm off its middle"), WidestInDoor),
	         WidestInDoor <= 62.1);

	// Back out, still looking in: the hero in the street and the lens behind them in the street
	Walk(150.0, -1000.0);
	Set.Settle();
	TestTrue(TEXT("T-ENG-43 street framing again"), FMath::IsNearlyEqual(Set.Camera->GetPose().DistanceCm, 350.0, 0.5));
	// Out and in again looking at the street: the lens follows from inside, then waits outside while they enter
	Set.Place(FVector(100.0, 0.0, 0.0), 180.0);
	Set.Settle();
	Walk(100.0, -1000.0);
	Walk(-1000.0, 100.0);
	TestFalse(TEXT("T-ENG-43 no wall in the picture's corner"), Set.bWentThroughWall);
	TestFalse(TEXT("T-ENG-43 never inside the head"), Set.bSawInsideHead);
	TestTrue(FString::Printf(TEXT("T-ENG-43 the lens moves %.2f cm in a frame at most"), Set.WorstMoveCm),
	         Set.WorstMoveCm <= LongestMoveCm);
	return !HasAnyErrors();
}

// T-ENG-43: A shed of the city is a roof on posts. It keeps the street's framing, and a house beside it is a room.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraShedT43Test, "Murim.Runtime.HeroCamera.T_ENG_43_OpenShedIsNoRoom",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraShedT43Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	const FMurimScopedCityData City(EMurimCityData::Crossings);
	TArray<FMurimCrossingsLot> Lots;
	UMurimConfigFileLoader::LoadCrossingsLots(Lots);
	const FMurimCrossingsLot* Shed = Lots.FindByPredicate([](const FMurimCrossingsLot& Lot) { return Lot.bOpenAir; });
	const FMurimCrossingsLot* House = Lots.FindByPredicate([](const FMurimCrossingsLot& Lot) { return !Lot.bOpenAir; });
	if (!TestTrue(TEXT("T-ENG-43 the city has a shed and a house"), Shed && House))
	{
		return false;
	}
	for (const FMurimCrossingsLot* Lot : {Shed, House})
	{
		FSet Set(true);
		if (!TestTrue(TEXT("T-ENG-43 hero and camera"), Set.Init()))
		{
			return false;
		}
		const UMurimTimeWeatherSubsystem* Weather = Set.Scope.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		TestTrue(TEXT("T-ENG-43 the weather knows its sheds"),
		         Weather && Weather->IsOpenAirBuilding(Lot->Id) == Lot->bOpenAir);
		AMurimInteriorShelterVolume* Dry = Set.Scope.World->SpawnActor<AMurimInteriorShelterVolume>();
		Dry->ConfigureShelterBox(Lot->Id, FVector(0.0, 0.0, 150.0), FVector(800.0, 800.0, 160.0));
		Set.Place(FVector::ZeroVector, 0.0);
		Set.Settle();
		TestTrue(FString::Printf(TEXT("T-ENG-43 %s is framed at %.0f cm"), *Lot->Id, Set.Camera->GetPose().DistanceCm),
		         FMath::IsNearlyEqual(Set.Camera->GetPose().DistanceCm, Lot->bOpenAir ? 350.0 : 250.0, 0.5));
	}
	return !HasAnyErrors();
}

// T-ENG-44: A 1.6 m doorway and a 2 m corridor at a walk, a jog and a sprint. The offset fits, so nothing pulls in.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraDoorwayT44Test, "Murim.Runtime.HeroCamera.T_ENG_44_Doorway",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraDoorwayT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	FSet Set;
	if (!TestTrue(TEXT("T-ENG-44 hero and camera"), Set.Init()))
	{
		return false;
	}
	Set.Box(FVector(0.0, 280.0, 150.0), FVector(WallCm, 200.0, 150.0)); // A gate 160 cm wide at X 0
	Set.Box(FVector(0.0, -280.0, 150.0), FVector(WallCm, 200.0, 150.0));
	for (const double Speed : {140.0, 380.0, 590.0})
	{
		Set.Place(FVector(-800.0, 0.0, 0.0), 0.0);
		Set.Settle(0.5);
		double Nearest = 1000.0;
		for (double X = -800.0; X < 900.0; X += Speed * Frame60)
		{
			Set.MoveBody(FVector(X, 0.0, 0.0));
			Nearest = FMath::Min(Nearest, Set.Step().DistanceCm);
		}
		TestTrue(FString::Printf(TEXT("T-ENG-44 at %.0f cm/s the view stays back, %.0f cm at least"), Speed, Nearest),
		         Nearest > 345.0);
		Set.Settle();
		TestTrue(TEXT("T-ENG-44 the offset returns"),
		         FMath::IsNearlyEqual(Set.Camera->GetPose().SideOffsetCm, 75.0, 1.0));
	}
	// Backward through the gate at each gait: the jambs reach the lens first
	for (const double Speed : {140.0, 380.0, 590.0})
	{
		Set.Place(FVector(900.0, 0.0, 0.0), 0.0);
		Set.Settle(0.5);
		double Nearest = 1000.0;
		for (double X = 900.0; X > -800.0; X -= Speed * Frame60)
		{
			Set.MoveBody(FVector(X, 0.0, 0.0));
			Nearest = FMath::Min(Nearest, Set.Step().DistanceCm);
		}
		TestTrue(FString::Printf(TEXT("T-ENG-44 backward at %.0f cm/s, %.0f cm at least"), Speed, Nearest),
		         Nearest > 345.0);
	}
	Set.Place(FVector(900.0, 0.0, 0.0), 0.0);
	Set.Settle();
	// A closed end behind the hero blocks. What clears comes back.
	UBoxComponent* Shut = Set.Box(FVector(700.0, 0.0, 150.0), FVector(WallCm, 400.0, 150.0));
	Set.Step();
	const FMurimHeroCameraPose Blocked = Set.Camera->GetPose();
	TestTrue(TEXT("T-ENG-44 pulls in on the same frame"), Blocked.bPulledIn && Blocked.LensCm.X > 720.0 + 17.0);
	Shut->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Set.Settle(0.15);
	TestTrue(TEXT("T-ENG-44 waits"), Set.Camera->GetPose().DistanceCm < Blocked.DistanceCm + 1.0);
	Set.Settle(1.0);
	TestTrue(TEXT("T-ENG-44 returns"), FMath::IsNearlyEqual(Set.Camera->GetPose().DistanceCm, 350.0, 0.5));
	TestFalse(TEXT("T-ENG-44 no wall in the picture's corner"), Set.bWentThroughWall);
	return !HasAnyErrors();
}

// T-ENG-45: Down and up a public flight, 17.9 cm by 29.5 cm. The treads behind the hero must not close the view.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraStairT45Test, "Murim.Runtime.HeroCamera.T_ENG_45_Stair",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraStairT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	constexpr int32 Treads = 24;
	constexpr double Rise = 17.9;
	constexpr double Depth = 29.5;
	FSet Set;
	if (!TestTrue(TEXT("T-ENG-45 hero and camera"), Set.Init()))
	{
		return false;
	}
	const double Top = Treads * Rise;
	Set.Box(FVector(-1000.0, 0.0, Top * 0.5), FVector(1000.0, 300.0, Top * 0.5)); // The landing, down toward +X
	for (int32 Index = 0; Index < Treads - 1; ++Index)
	{
		const double Height = Top - (Index + 1) * Rise;
		Set.Box(FVector((Index + 0.5) * Depth, 0.0, Height * 0.5), FVector(Depth * 0.5, 300.0, Height * 0.5));
	}
	const auto FeetAt = [&](double X)
	{
		const double Down = FMath::Clamp(X / Depth, 0.0, static_cast<double>(Treads));
		return FVector(X, 0.0, Top - Down * Rise); // Along the nosings, as the body is eased
	};
	// By hand, so the slope has to come from the ground behind
	for (const double Speed : {60.0, 180.0, 330.0})
	{
		Set.WorstMoveCm = 0.0;
		Set.Place(FeetAt(-500.0), 0.0);
		Set.Settle(0.5);
		double Nearest = 1000.0;
		double LargestPull = 0.0;
		double Narrowest = 1000.0;
		FMurimHeroCameraPose Worst;
		FVector WorstFeet = FVector::ZeroVector;
		bool bTilted = false;
		for (double X = -500.0; X < 1300.0; X += Speed * Frame60)
		{
			const double Before = Set.Camera->GetPose().DistanceCm;
			Set.MoveBody(FeetAt(X));
			const FMurimHeroCameraPose& Pose = Set.Step();
			Nearest = FMath::Min(Nearest, Pose.DistanceCm);
			LargestPull = FMath::Max(LargestPull, Before - Pose.DistanceCm);
			bTilted |= Pose.PitchDeg != -3.0;
			if (Pose.SideOffsetCm < Narrowest)
			{
				Narrowest = Pose.SideOffsetCm;
				Worst = Pose;
				WorstFeet = Set.Feet;
			}
		}
		const FString Name = FString::Printf(TEXT("T-ENG-45 down at %.0f cm/s: "), Speed);
		// 31 degrees leave about 205 cm behind a view that keeps her head in the upper half of the picture
		TestTrue(Name + FString::Printf(TEXT("nearest %.0f cm"), Nearest), Nearest > 200.0);
		TestTrue(Name + FString::Printf(TEXT("closes by %.1f cm in a frame at most"), LargestPull), LargestPull < 8.0);
		TestTrue(Name + FString::Printf(TEXT("a flight 6 m wide leaves the offset alone, %.1f cm"), Narrowest) +
		             DescribeWay(Set.Scope.World, Worst, WorstFeet),
		         Narrowest > 74.0);
		TestFalse(Name + TEXT("the view is never tilted for the player"), bTilted);
		Set.Settle();
		TestTrue(Name + TEXT("full distance on the flat"),
		         FMath::IsNearlyEqual(Set.Camera->GetPose().DistanceCm, 350.0, 0.5));
	}
	// Down and to a halt near the foot, where the last treads are still behind the hero. Nothing may pull the view in
	for (double Stop = 660.0; Stop <= 960.0; Stop += 100.0)
	{
		Set.Place(FeetAt(300.0), 0.0);
		int32 PulledIn = 0;
		FString Way;
		for (int32 Frame = 0; Frame < 420; ++Frame)
		{
			Set.MoveBody(FeetAt(FMath::Min(Stop, 300.0 + Frame * 180.0 * Frame60)));
			const FMurimHeroCameraPose& Pose = Set.Step();
			if (Pose.bPulledIn && ++PulledIn == 1)
			{
				Way = DescribeWay(Set.Scope.World, Pose, Set.Feet);
			}
		}
		TestTrue(FString::Printf(TEXT("T-ENG-45 halt at %.0f cm, pulled in for %d frames"), Stop, PulledIn) + Way,
		         PulledIn == 0);
	}
	Set.Place(FeetAt(1200.0), 180.0); // Up again, the flight in front
	Set.Settle(0.5);
	double Nearest = 1000.0;
	for (double X = 1200.0; X > -500.0; X -= 180.0 * Frame60)
	{
		Set.MoveBody(FeetAt(X));
		Nearest = FMath::Min(Nearest, Set.Step().DistanceCm);
	}
	TestTrue(FString::Printf(TEXT("T-ENG-45 climbing keeps the distance, %.0f cm"), Nearest), Nearest > 345.0);
	TestFalse(TEXT("T-ENG-45 no tread in the picture's corner"), Set.bWentThroughWall);
	return !HasAnyErrors();
}

namespace MurimHeroCameraRuntimeTest
{
/** A flight, a landing and a short flight, down toward +X from the landing's edge at X 0. */
struct FFlightHere
{
	static constexpr double LandingCm = 200.0;
	static constexpr double FootZ = 200.0; // The city's water lies at 0
	static constexpr int32 LongRises = 20;
	static constexpr int32 ShortRises = 8;

	double TreadCm = 32.0;
	double RiseCm = 17.8;
	double Y = 0.0;

	double TopZ() const
	{
		return FootZ + (LongRises + ShortRises) * RiseCm;
	}
	double LongCm() const
	{
		return (LongRises - 1) * TreadCm;
	}
	double EndCm() const
	{
		return LongCm() + LandingCm + (ShortRises - 1) * TreadCm;
	}
};

/** The hero on her own legs, with her own stair probe, in a world that the engine ticks. */
struct FStairWalk
{
	bool Init()
	{
		if (!Set.Scope.World || !Set.Scope.World->AreActorsInitialized())
		{
			return false;
		}
		Set.Scope.World->GetWorldSettings()->NotifyBeginPlay(); // No game mode does it here
		if (!Set.Init())
		{
			return false;
		}
		Set.Box(FVector(0.0, 0.0, FFlightHere::FootZ - 50.0), FVector(5000.0, 5000.0, 50.0));
		Set.Hero->PlaceAt(FVector(-4000.0, -4000.0, FFlightHere::FootZ), 0.0);
		for (int32 Frame = 0; Frame < 22; ++Frame) // The editor holds a walking character up for the first second
		{
			Tick(0.05);
		}
		// Without this check a world that does not tick her would only run into every time limit
		const FVector From = Set.Hero->GetFeetCm();
		FMurimHeroIntent Go;
		Go.MoveDir = FMurimVec2{1.0, 0.0};
		for (int32 Frame = 0; Frame < 30; ++Frame)
		{
			Set.Hero->SetIntent(Go);
			Tick(Frame60);
		}
		return FVector::Dist2D(From, Set.Hero->GetFeetCm()) > 80.0;
	}

	void Build(const FFlightHere& Flight)
	{
		const auto Block = [&](double FromX, double ToX, double Top)
		{
			const double Low = FFlightHere::FootZ - 10.0;
			Set.Box(FVector(0.5 * (FromX + ToX), Flight.Y, 0.5 * (Low + Top)),
			        FVector(0.5 * (ToX - FromX), 400.0, 0.5 * (Top - Low)));
		};
		Block(-1500.0, 0.0, Flight.TopZ());
		for (int32 Index = 1; Index < FFlightHere::LongRises; ++Index)
		{
			Block((Index - 1) * Flight.TreadCm, Index * Flight.TreadCm, Flight.TopZ() - Index * Flight.RiseCm);
		}
		const double Lower = Flight.LongCm() + FFlightHere::LandingCm;
		Block(Flight.LongCm(), Lower, Flight.TopZ() - FFlightHere::LongRises * Flight.RiseCm);
		for (int32 Index = 1; Index < FFlightHere::ShortRises; ++Index)
		{
			Block(Lower + (Index - 1) * Flight.TreadCm, Lower + Index * Flight.TreadCm,
			      Flight.TopZ() - (FFlightHere::LongRises + Index) * Flight.RiseCm);
		}
	}

	void Tick(double Seconds)
	{
		++GFrameCounter; // Without this the engine takes every later tick for the first one and skips it
		Set.Scope.World->Tick(ELevelTick::LEVELTICK_All, static_cast<float>(Seconds));
	}

	/** Step the hero body and camera directly in the engine's order after Init() has verified UWorld::Tick. */
	void StepHero(double Seconds)
	{
		++GFrameCounter;
		if (UMurimHeroMovementComponent* Body = Set.Hero->GetHeroMovement())
		{
			Body->TickComponent(static_cast<float>(Seconds), LEVELTICK_All, &Body->PrimaryComponentTick);
		}
		Set.Hero->Tick(static_cast<float>(Seconds));
	}

	/** Down the picture, 0 at its top, for a height above the feet as the body is drawn. */
	double DownThePicture(double HeightCm) const
	{
		const FMurimHeroCameraPose& Pose = Set.Camera->GetPose();
		const FVector To = DrawnFeet() + FVector(0.0, 0.0, HeightCm) - Vec(Pose.LensCm);
		const FVector Local = FRotator(Pose.PitchDeg, Pose.YawDeg, 0.0).UnrotateVector(To);
		const double TanUp = FMath::Tan(FMath::DegreesToRadians(Pose.FovDeg * 0.5)) * 9.0 / 16.0;
		return 0.5 - 0.5 * Local.Z / (Local.X * TanUp);
	}

	FVector DrawnFeet() const
	{
		return Set.Hero->GetFeetCm() + FVector(0.0, 0.0, Set.Hero->GetHeroMovement()->GetVisualOffsetCm());
	}

	struct FSeen
	{
		double Head = 0.0; // The lowest on the steady part of the long flight
		double HeadHigh = 1.0;
		double Bent = 0.0;         // The same with her head at 155 cm, as low as a run downstairs brings it
		double BentAnywhere = 0.0; // and from the first step to the last, both ends and the landing included
		double Knee = 0.0;
		double KneeAnywhere = 0.0;
		double LeastShare = 1.0; // Of the wanted distance. Less than 1 is a tread that stopped the lens
		double StepCm = 0.0;     // The lens in one frame, but for pulling in
		double PullCm = 0.0;     // Pulling in, in one frame
		double HopCm = 0.0;      // The lens against her body, up or down in one frame
		FString HopAt;
		double LeastSideCm = 1e6;
		double DistanceCm = 0.0; // On the middle of the long flight, on average
		double AirSec = 0.0;
		bool bThere = false;
	};

	/** From level ground to level ground. Way is 1 down and -1 up. The view may point aside of it. */
	FSeen Take(const FFlightHere& Flight, EMurimHeroGait Gait, double Way, int32 Fps, double AsideDeg = 0.0,
	           double JumpAtX = 1e9)
	{
		const bool bDown = Way > 0.0;
		Set.Hero->SetIntent(FMurimHeroIntent{});
		Set.Hero->PlaceAt(
		    FVector(bDown ? -450.0 : Flight.EndCm() + 450.0, Flight.Y, bDown ? Flight.TopZ() : FFlightHere::FootZ),
		    bDown ? 0.0 : 180.0);
		Set.Camera->SnapBehindHero((bDown ? 0.0 : 180.0) + AsideDeg);
		FMurimHeroIntent Go;
		Go.MoveDir = FMurimVec2{Way, 0.0};
		Go.bSprint = Gait == EMurimHeroGait::Sprint;
		Go.bWalk = Gait == EMurimHeroGait::Walk;
		FSeen Seen;
		int32 Middle = 0;
		FMurimHeroCameraPose Last = Set.Camera->GetPose();
		double LastAbove = Last.LensCm.Z - DrawnFeet().Z;
		for (int32 Frame = 0; Frame < 40 * Fps && !Seen.bThere; ++Frame)
		{
			Go.bJumpPressed = Set.Hero->GetFeetCm().X >= JumpAtX;
			JumpAtX = Go.bJumpPressed ? 1e9 : JumpAtX;
			Set.Hero->SetIntent(Go);
			StepHero(1.0 / Fps);
			Seen.AirSec += Set.Hero->GetMotion().bGrounded ? 0.0 : 1.0 / Fps;
			const FMurimHeroCameraPose& Pose = Set.Camera->GetPose();
			const double X = Set.Hero->GetFeetCm().X;
			const double Above = Pose.LensCm.Z - DrawnFeet().Z;
			const bool bPulled = Pose.bPulledIn && Pose.DistanceCm < Last.DistanceCm;
			double& Move = bPulled ? Seen.PullCm : Seen.StepCm;
			Move = FMath::Max(Move, bPulled ? Last.DistanceCm - Pose.DistanceCm
			                                : FVector::Dist(Vec(Pose.LensCm), Vec(Last.LensCm)));
			if (FMath::Abs(Above - LastAbove) > Seen.HopCm)
			{
				Seen.HopCm = FMath::Abs(Above - LastAbove);
				Seen.HopAt =
				    FString::Printf(TEXT("at X %.0f, lens %.1f, capsule %.1f, body %.1f above it"), X, Pose.LensCm.Z,
				                    Set.Hero->GetFeetCm().Z, Set.Hero->GetHeroMovement()->GetVisualOffsetCm());
			}
			Seen.LeastShare = FMath::Min(Seen.LeastShare, Pose.DistanceCm / Pose.WantedDistanceCm);
			Seen.LeastSideCm = FMath::Min(Seen.LeastSideCm, Pose.SideOffsetCm);
			Last = Pose;
			LastAbove = Above;
			if (X > 0.0 && X < Flight.EndCm())
			{
				Seen.BentAnywhere = FMath::Max(Seen.BentAnywhere, DownThePicture(155.0));
				Seen.KneeAnywhere = FMath::Max(Seen.KneeAnywhere, DownThePicture(50.0));
			}
			const double Done = X / Flight.LongCm();
			if (bDown ? Done > 0.6 && Done < 0.95 : Done < 0.4 && Done > 0.05)
			{
				Seen.Head = FMath::Max(Seen.Head, DownThePicture(168.0));
				Seen.HeadHigh = FMath::Min(Seen.HeadHigh, DownThePicture(168.0));
				Seen.Bent = FMath::Max(Seen.Bent, DownThePicture(155.0));
				Seen.Knee = FMath::Max(Seen.Knee, DownThePicture(50.0));
				Seen.DistanceCm += (Pose.DistanceCm - Seen.DistanceCm) / ++Middle;
			}
			Seen.bThere = bDown ? X > Flight.EndCm() + 350.0 : X < -350.0;
		}
		return Seen;
	}

	FMurimScopedCityData City{EMurimCityData::Crossings};
	FSet Set{false, true};
};
} // namespace MurimHeroCameraRuntimeTest

// T-ENG-45: On her own legs down and up the city's median and steepest public flight: the head no lower than the middle
// of the picture, the knees in it where the slope leaves room for them, no tread at the lens, no hop at the ends.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraStairFrameT45Test, "Murim.Runtime.HeroCamera.T_ENG_45_FramedOnStairs",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraStairFrameT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	FStairWalk Stairs;
	if (!TestTrue(TEXT("T-ENG-45 the hero walks in her world"), Stairs.Init()))
	{
		return false;
	}
	const FFlightHere Median{32.0, 17.8, 0.0};
	const FFlightHere Steepest{26.0, 17.9, 2000.0};
	Stairs.Build(Median);
	Stairs.Build(Steepest);
	const TPair<EMurimHeroGait, const TCHAR*> Gaits[] = {{EMurimHeroGait::Walk, TEXT("walk")},
	                                                     {EMurimHeroGait::Jog, TEXT("jog")},
	                                                     {EMurimHeroGait::Sprint, TEXT("sprint")}};
	for (const bool bMedian : {true, false})
	{
		const FFlightHere& Flight = bMedian ? Median : Steepest;
		for (const int32 Fps : {30, 60, 120})
		{
			for (const TPair<EMurimHeroGait, const TCHAR*>& Gait : Gaits)
			{
				const FString Name = FString::Printf(TEXT("T-ENG-45 %s flight, %s at %d fps, "),
				                                     bMedian ? TEXT("median") : TEXT("steepest"), Gait.Value, Fps);
				const double MostStepCm = LongestMoveCm * FMath::Max(1.0, 60.0 / Fps);
				for (const double Way : {1.0, -1.0})
				{
					// Orthogonal 7-run matrix across both flights, all 3 gaits, both dirs, 30/60/120 fps, and all
					// knee/end branches.
					const bool bRun = bMedian ? ((Fps == 30 && Gait.Key == EMurimHeroGait::Walk && Way < 0.0) ||
					                             (Fps == 60 && ((Gait.Key == EMurimHeroGait::Jog && Way > 0.0) ||
					                                            (Gait.Key == EMurimHeroGait::Sprint && Way < 0.0))) ||
					                             (Fps == 120 && Gait.Key == EMurimHeroGait::Jog && Way > 0.0))
					                          : ((Fps == 60 && ((Gait.Key == EMurimHeroGait::Walk && Way < 0.0) ||
					                                            (Gait.Key == EMurimHeroGait::Jog && Way > 0.0))) ||
					                             (Fps == 120 && Gait.Key == EMurimHeroGait::Sprint && Way > 0.0));
					if (!bRun)
					{
						continue;
					}
					const FStairWalk::FSeen Seen = Stairs.Take(Flight, Gait.Key, Way, Fps);
					const FString Case = Name + (Way > 0.0 ? TEXT("down: ") : TEXT("up: "));
					if (!TestTrue(Case + TEXT("arrives"), Seen.bThere))
					{
						return false; // Nothing measured on the way would mean anything
					}
					TestTrue(Case + FString::Printf(
					                    TEXT("head %.1f to %.1f%% down the picture, %.1f%% when bent, %.0f cm"),
					                    100.0 * Seen.HeadHigh, 100.0 * Seen.Head, 100.0 * Seen.Bent, Seen.DistanceCm),
					         Seen.HeadHigh > 0.34 && Seen.Head < 0.5 && Seen.Bent < 0.5);
					// At a sprint the first treads fall away for a moment before the lens has come in
					TestTrue(Case + FString::Printf(TEXT("%.1f%% when bent, ends included"), 100.0 * Seen.BentAnywhere),
					         Seen.BentAnywhere < 0.53);
					// The steepest flight leaves 183 cm behind her at a level tilt. That is 112% for her knees
					const bool bRoomForKnees = bMedian || Way < 0.0;
					TestTrue(Case + FString::Printf(TEXT("knees at %.1f%%"), 100.0 * Seen.Knee),
					         Seen.Knee < (bRoomForKnees ? 1.01 : 1.13));
					// At the head of a flight her body falls away for a moment, faster the faster she comes. The lens
					// may not follow at once, or the whole picture would drop with her. That is 102% on the
					// median flight, 114 on the steepest and 117 there at a sprint
					const double AtTheEnds = bRoomForKnees ? 1.03 : Gait.Key == EMurimHeroGait::Sprint ? 1.175 : 1.15;
					TestTrue(Case + FString::Printf(TEXT("knees at %.1f%%, ends included"), 100.0 * Seen.KneeAnywhere),
					         Seen.KneeAnywhere < AtTheEnds);
					TestTrue(Case +
					             FString::Printf(TEXT("treads leave %.0f%% of the distance"), 100.0 * Seen.LeastShare),
					         Seen.LeastShare > 0.95);
					TestTrue(Case + FString::Printf(TEXT("offset %.1f cm at least"), Seen.LeastSideCm),
					         Seen.LeastSideCm > 0.95 * 74.0);
					TestTrue(Case + FString::Printf(TEXT("the lens moves %.1f cm in a frame"), Seen.StepCm),
					         Seen.StepCm <= MostStepCm);
					TestTrue(Case + FString::Printf(TEXT("and %.1f cm against her body, %s"), Seen.HopCm, *Seen.HopAt),
					         Seen.HopCm <= 240.0 / Fps);
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-ENG-45: The view turned aside on the steepest public flight, after a gentle and after a steep one. The slope is
// that of the ground under the lens at every angle, and never that of the flight before.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraStairAsideT45Test,
                                 "Murim.Runtime.HeroCamera.T_ENG_45_ViewAsideOnStairs",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraStairAsideT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	FStairWalk Stairs;
	if (!TestTrue(TEXT("T-ENG-45 the hero walks in her world"), Stairs.Init()))
	{
		return false;
	}
	const FFlightHere Steep{26.0, 17.9, 0.0};
	const FFlightHere Gentle{44.0, 10.6, 2000.0};
	Stairs.Build(Steep);
	Stairs.Build(Gentle);
	constexpr int32 Fps = 60;
	for (const double AsideDeg : {0.0, 30.0, 45.0, 60.0, -30.0, -45.0, -60.0})
	{
		double Distances[2] = {};
		for (const bool bAfterGentle : {true, false})
		{
			const bool bWalked = Stairs.Take(bAfterGentle ? Gentle : Steep, EMurimHeroGait::Sprint, 1.0, Fps).bThere;
			const FStairWalk::FSeen Seen = Stairs.Take(Steep, EMurimHeroGait::Jog, 1.0, Fps, AsideDeg);
			const FString Case = FString::Printf(TEXT("T-ENG-45 view %.0f degrees aside, after a %s flight: "),
			                                     AsideDeg, bAfterGentle ? TEXT("gentle") : TEXT("steep"));
			if (!TestTrue(Case + TEXT("arrives"), bWalked && Seen.bThere))
			{
				return false;
			}
			Distances[bAfterGentle ? 0 : 1] = Seen.DistanceCm;
			TestTrue(Case + FString::Printf(TEXT("the lens moves %.1f cm in a frame"), Seen.StepCm),
			         Seen.StepCm <= LongestMoveCm);
			TestTrue(Case + FString::Printf(TEXT("a tread pulls it in by %.1f cm in a frame, to %.0f%%"), Seen.PullCm,
			                                100.0 * Seen.LeastShare),
			         Seen.PullCm <= LongestMoveCm && Seen.LeastShare > 0.9);
		}
		TestTrue(
		    FString::Printf(TEXT("T-ENG-45 view %.0f degrees aside: %.0f cm after a gentle flight, %.0f after a steep"),
		                    AsideDeg, Distances[0], Distances[1]),
		    FMath::Abs(Distances[0] - Distances[1]) < 3.0 && Distances[0] > 150.0);
	}
	return !HasAnyErrors();
}

// T-ENG-45: Jumps onto a flight, on it and off it. In the air her legs report no stairs, but the flight is still there.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraStairJumpT45Test, "Murim.Runtime.HeroCamera.T_ENG_45_JumpsOnStairs",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraStairJumpT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	FStairWalk Stairs;
	if (!TestTrue(TEXT("T-ENG-45 the hero walks in her world"), Stairs.Init()))
	{
		return false;
	}
	const FFlightHere Steep{26.0, 17.9, 0.0};
	Stairs.Build(Steep);
	for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
	{
		const TArray<double> JumpPositions =
		    (Gait == EMurimHeroGait::Jog) ? TArray<double>{-100.0, 330.0} : TArray<double>{-200.0, 150.0};
		for (const double AtX : JumpPositions)
		{
			const FStairWalk::FSeen Seen = Stairs.Take(Steep, Gait, 1.0, 60, 0.0, AtX);
			const FString Case = FString::Printf(TEXT("T-ENG-45 a jump at %.0f cm, %s: "), AtX,
			                                     Gait == EMurimHeroGait::Jog ? TEXT("jog") : TEXT("sprint"));
			if (!TestTrue(Case + FString::Printf(TEXT("arrives, %.2f s in the air"), Seen.AirSec),
			              Seen.bThere && Seen.AirSec > 0.4))
			{
				return false;
			}
			TestTrue(Case + FString::Printf(TEXT("pulled in by %.1f cm in a frame, to %.0f%%"), Seen.PullCm,
			                                100.0 * Seen.LeastShare),
			         Seen.PullCm <= LongestMoveCm);
		}
	}
	return !HasAnyErrors();
}

// T-ENG-45: Ground that is no flight, or one that the view passes over, never changes the distance.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraNoStairT45Test, "Murim.Runtime.HeroCamera.T_ENG_45_NoFlightNoReaction",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraNoStairT45Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	struct FGround
	{
		const TCHAR* Name;
		int32 Steps;
		double EveryCm;
		double RiseCm;
	};
	for (const FGround& Ground :
	     {FGround{TEXT("a ledge of 45 cm"), 1, 31.0, 45.0}, FGround{TEXT("two steps"), 2, 31.0, 17.0},
	      FGround{TEXT("kerbs 1.5 m apart"), 4, 150.0, 15.0}, FGround{TEXT("a porch of three steps"), 3, 31.0, 17.0},
	      FGround{TEXT("a porch of five steps"), 5, 31.0, 17.5}})
	{
		FSet Set;
		if (!TestTrue(TEXT("T-ENG-45 hero and camera"), Set.Init()))
		{
			return false;
		}
		const double Whole = Ground.Steps * Ground.RiseCm;
		for (int32 Index = 0; Index < Ground.Steps; ++Index)
		{
			const double Top = Whole - Index * Ground.RiseCm;
			const double From = Index == 0 ? -1500.0 : (Index - 1) * Ground.EveryCm;
			const double To = Index * Ground.EveryCm;
			Set.Box(FVector(0.5 * (From + To), 0.0, 0.5 * Top), FVector(0.5 * (To - From), 600.0, 0.5 * Top));
		}
		for (const double YawDeg : {0.0, 25.0})
		{
			for (const double Speed : {140.0, 380.0, 590.0})
			{
				if (Speed == 140.0 && (YawDeg != 0.0 || (Ground.Steps != 1 && Ground.Steps != 5)))
				{
					continue;
				}
				Set.Place(FVector(-500.0, 0.0, Whole), YawDeg);
				Set.Settle(0.5);
				double Least = 1e6;
				for (double X = -500.0; X < 900.0; X += Speed * Frame60)
				{
					const double Down =
					    FMath::Clamp((X + 0.5 * Ground.EveryCm) / Ground.EveryCm, 0.0, 1.0 * Ground.Steps);
					Set.MoveBody(FVector(X, 0.0, Whole - Down * Ground.RiseCm));
					Least = FMath::Min(Least, Set.Step().WantedDistanceCm);
				}
				TestTrue(FString::Printf(TEXT("T-ENG-45 %s, view %.0f degrees aside, at %.0f cm/s: %.1f cm at least"),
				                         Ground.Name, YawDeg, Speed, Least),
				         Least > 349.5);
			}
		}
	}
	return !HasAnyErrors();
}

// T-ENG-46: The fade reaches all seven sections of Hua Yan, keeps her own materials beneath and comes back whole.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraFadeT46Test, "Murim.Runtime.HeroCamera.T_ENG_46_FadeCoversHer",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraFadeT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/HuaYan/SK_HuaYan.SK_HuaYan"));
	FSet Set;
	if (!TestNotNull(TEXT("T-ENG-46 SK_HuaYan"), Mesh) || !TestTrue(TEXT("T-ENG-46 hero and camera"), Set.Init()))
	{
		return false;
	}
	USkeletalMeshComponent* Body = Set.Hero->GetMesh();
	Body->SetSkeletalMeshAsset(Mesh);
	TestEqual(TEXT("T-ENG-46 seven sections"), Body->GetNumMaterials(), 7);
	TArray<UMaterialInterface*> Own;
	for (int32 Slot = 0; Slot < Body->GetNumMaterials(); ++Slot)
	{
		Own.Add(Body->GetMaterial(Slot));
		float Default = 0.0f;
		TestTrue(FString::Printf(TEXT("T-ENG-46 slot %d has HeroOpacity, solid by default"), Slot),
		         Own[Slot] && Own[Slot]->GetScalarParameterValue(FName(TEXT("HeroOpacity")), Default) &&
		             Default == 1.0f);
	}
	const auto ExpectOpacity = [&](const TCHAR* When)
	{
		const double Wanted = Set.Camera->GetPose().HeroOpacity;
		for (int32 Slot = 0; Slot < Own.Num(); ++Slot)
		{
			const UMaterialInstanceDynamic* Now = Cast<UMaterialInstanceDynamic>(Body->GetMaterial(Slot));
			float Shown = -1.0f;
			TestTrue(FString::Printf(TEXT("T-ENG-46 slot %d %s"), Slot, When),
			         Now && Now->Parent == Own[Slot] &&
			             Now->GetScalarParameterValue(FName(TEXT("HeroOpacity")), Shown) &&
			             FMath::IsNearlyEqual(Shown, static_cast<float>(Wanted), 0.002f));
		}
		TestEqual(FString::Printf(TEXT("T-ENG-46 drawn only while visible, %s"), When), Body->bRenderInMainPass != 0,
		          Wanted > 0.01);
	};
	UBoxComponent* Wall = Set.Box(FVector(-110.0, 0.0, 150.0), FVector(20.0, 500.0, 150.0)); // Face at X -90
	Set.Place(FVector::ZeroVector, 0.0);
	TestTrue(TEXT("T-ENG-46 half faded at 0.7 m"),
	         Set.Camera->GetPose().HeroOpacity > 0.1 && Set.Camera->GetPose().HeroOpacity < 0.9);
	ExpectOpacity(TEXT("fades"));
	Set.MoveBody(FVector(-40.0, 0.0, 0.0));
	Set.Step();
	TestEqual(TEXT("T-ENG-46 gone against the wall"), Set.Camera->GetPose().HeroOpacity, 0.0);
	ExpectOpacity(TEXT("is gone"));
	Wall->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Set.Settle();
	TestEqual(TEXT("T-ENG-46 whole again"), Set.Camera->GetPose().HeroOpacity, 1.0);
	ExpectOpacity(TEXT("comes back"));
	return !HasAnyErrors();
}

namespace MurimHeroCameraRuntimeTest
{
/** Counts how often a view goes in and comes out again. Moves of up to 30 cm do not count. */
struct FStrokes
{
	int32 In = 0;
	double NearestCm = 1e6;
	double TurnCm = 0.0; // The farthest since it came out, or the nearest since it went in
	bool bOut = true;

	void Add(double DistanceCm)
	{
		NearestCm = FMath::Min(NearestCm, DistanceCm);
		TurnCm = bOut ? FMath::Max(TurnCm, DistanceCm) : FMath::Min(TurnCm, DistanceCm);
		if (FMath::Abs(DistanceCm - TurnCm) > 30.0)
		{
			In += bOut ? 1 : 0;
			bOut = !bOut;
			TurnCm = DistanceCm;
		}
	}
};

/** Moves her and the view evenly and counts how often the view goes in. */
FStrokes Move(FSet& Set, const FVector& VelocityCmPerSec, double TurnDegPerSec, double Seconds, int32 Fps)
{
	FStrokes Strokes;
	Strokes.Add(Set.Camera->GetPose().DistanceCm);
	const FVector From = Set.Feet;
	for (int32 Frame = 1; Frame <= FMath::RoundToInt32(Seconds * Fps); ++Frame)
	{
		Set.MoveBody(From + VelocityCmPerSec * (static_cast<double>(Frame) / Fps));
		Strokes.Add(Set.Step(TurnDegPerSec / Fps, 1.0 / Fps).DistanceCm);
	}
	return Strokes;
}

/** Tilts the view by this much in half a second and waits. */
void Tilt(FSet& Set, double UpDeg, double WaitSec)
{
	for (int32 Frame = 0; Frame < 30; ++Frame)
	{
		Set.Camera->AddLookCounts(0.0, -UpDeg / 30.0 / FMurimHeroCameraConfig{}.MouseDegPerCount);
		Set.Step();
	}
	Set.Settle(WaitSec);
}
} // namespace MurimHeroCameraRuntimeTest

// T-ENG-44: "Never pump" (docs/camera-baseline.md) while she walks along what the raised view sees over, past the
// city's own stove, and while the view turns before a low wall. One obstacle, one way in and one way out.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraMovingT44Test, "Murim.Runtime.HeroCamera.T_ENG_44_NoPumpingOnTheMove",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraMovingT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	FSet Low;
	FSet Shop;
	if (!TestTrue(TEXT("Worlds"), Low.Init() && Shop.Init()))
	{
		return false;
	}
	Low.Box(FVector(-90.0, 0.0, 65.0), FVector(10.0, 2000.0, 65.0)); // 130 cm high, 80 cm behind her
	const UStaticMeshComponent* Stove = AddCityPiece(Shop.Scope.World, TEXT("Furniture/SM_Stove_Range"));
	if (!TestNotNull(TEXT("SM_Stove_Range"), Stove))
	{
		return false;
	}
	AMurimInteriorShelterVolume* Dry = Shop.Scope.World->SpawnActor<AMurimInteriorShelterVolume>();
	Dry->ConfigureShelterBox(TEXT("TestShop"), FVector(0.0, 0.0, 150.0), FVector(900.0, 900.0, 160.0));
	const FBox Bounds = Stove->Bounds.GetBox();
	for (const int32 Fps : {30, 60, 120})
	{
		for (const double Speed : {140.0, 380.0})
		{
			const FString Pace = FString::Printf(TEXT(" at %.0f cm/s and %d fps: "), Speed, Fps);
			Low.Place(FVector(0.0, -760.0, 0.0), 0.0);
			Low.Settle(1.0);
			const FStrokes Along = Move(Low, FVector(0.0, Speed, 0.0), 0.0, 4.0, Fps);
			TestTrue(TEXT("T-ENG-44 along a 130 cm wall") + Pace +
			             FString::Printf(TEXT("goes in %d times, nearest %.0f cm"), Along.In, Along.NearestCm),
			         Along.In == 0);

			for (const double GapCm : {5.5, 45.0}) // From her side to its front, which is behind her
			{
				Shop.Place(FVector(-350.0, Bounds.Min.Y - 34.5 - GapCm, 0.0), -90.0);
				Shop.Settle(1.0);
				const FStrokes Past = Move(Shop, FVector(Speed, 0.0, 0.0), 0.0, 700.0 / Speed, Fps);
				TestTrue(TEXT("T-ENG-44 past the stove") + Pace +
				             FString::Printf(TEXT("goes in %d times, nearest %.0f cm"), Past.In, Past.NearestCm),
				         Past.In == 1 && Past.bOut);
			}
		}
		for (const double Turn : {20.0, 45.0, 90.0})
		{
			Low.Place(FVector::ZeroVector, -60.0);
			Low.Settle(1.0);
			const FStrokes Turned = Move(Low, FVector::ZeroVector, Turn, 120.0 / Turn, Fps);
			TestTrue(
			    FString::Printf(TEXT("T-ENG-44 turning before the wall at %.0f degrees a second and %d fps: goes in ")
			                        TEXT("%d times, nearest %.0f cm"),
			                    Turn, Fps, Turned.In, Turned.NearestCm),
			    Turned.In <= 1);
		}
	}
	return !HasAnyErrors();
}

// T-ENG-44: The raised and centred view of close quarters ends as soon as the usual one is free. A look up and level
// again must not leave it on, and the other shoulder must show.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraLookUpT44Test, "Murim.Runtime.HeroCamera.T_ENG_44_LookUpAndBack",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraLookUpT44Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	const auto CheckUsual = [this](const FSet& Set, const TCHAR* When, double SideCm)
	{
		const FMurimHeroCameraPose& Pose = Set.Camera->GetPose();
		TestTrue(FString::Printf(TEXT("T-ENG-44 %s: %.0f cm away, %.1f aside, looks from %.1f"), When, Pose.DistanceCm,
		                         Pose.SideOffsetCm, Pose.FollowPointCm.Z),
		         FMath::IsNearlyEqual(Pose.DistanceCm, 350.0, 1.0) &&
		             FMath::IsNearlyEqual(Pose.SideOffsetCm, SideCm, 1.0) &&
		             FMath::IsNearlyEqual(Pose.FollowPointCm.Z, 140.0, 1.0));
	};
	FMurimHeroCameraOptions Left; // Not by the key, which would save it for every other test
	Left.bLeftShoulder = true;
	FSet Look;
	FSet Held;
	if (!TestTrue(TEXT("Worlds"), Look.Init() && Held.Init()))
	{
		return false;
	}
	Look.Box(FVector(-110.0, 0.0, 55.0), FVector(10.0, 600.0, 55.0)); // 110 cm high, a metre behind her
	Look.Place(FVector::ZeroVector, 0.0);
	Look.Settle();
	CheckUsual(Look, TEXT("level over 110 cm"), 75.0);
	Tilt(Look, 33.0, 1.0);
	const double UpCm = Look.Camera->GetPose().DistanceCm;
	TestTrue(FString::Printf(TEXT("T-ENG-44 looking up brings the lens to %.0f cm"), UpCm), UpCm < 100.0);
	Tilt(Look, -33.0, 3.0);
	CheckUsual(Look, TEXT("level again"), 75.0);
	Look.Camera->SetOptions(Left);
	Look.Settle(3.0);
	CheckUsual(Look, TEXT("the other shoulder"), -75.0);

	Held.Box(FVector(-90.0, 0.0, 65.0), FVector(10.0, 600.0, 65.0)); // 130 cm high. Only the raised view sees over it
	Held.Place(FVector::ZeroVector, 0.0);
	Held.Settle();
	const double RaisedCm = Held.Camera->GetPose().FollowPointCm.Z;
	TestTrue(FString::Printf(TEXT("T-ENG-44 a 130 cm wall holds the view up at %.1f cm"), RaisedCm), RaisedCm > 150.0);
	Held.Camera->SetOptions(Left);
	const FStrokes Swapped = Move(Held, FVector::ZeroVector, 0.0, 2.0, 60);
	TestTrue(FString::Printf(TEXT("T-ENG-44 swapping while it does: goes in %d times, nearest %.0f cm"), Swapped.In,
	                         Swapped.NearestCm),
	         Swapped.In == 0);
	Move(Held, FVector(380.0, 0.0, 0.0), 0.0, 2.0, 60);
	Held.Settle(3.0);
	CheckUsual(Held, TEXT("away from the wall, the other shoulder"), -75.0);
	return !HasAnyErrors();
}

// T-ENG-46: The city's own lamp post, training post, tree and open shelf let the lens by. A house wall, a cabinet and a
// shelf with a back do not.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraClutterT46Test, "Murim.Runtime.HeroCamera.T_ENG_46_PostsAndSettings",
                                 MurimHeroCameraRuntimeTest::Flags)

bool FMurimHeroCameraClutterT46Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	const TPair<const TCHAR*, bool> Pieces[] = {
	    {TEXT("Street/SM_Lamp_Post"), false},      {TEXT("Furniture/SM_Post_Training"), false}, // Tall and slim
	    {TEXT("Furniture/SM_Cabinet_Tall"), true}, // As tall and wide as she is
	    {TEXT("Furniture/SM_Shelf_Books"), true},  {TEXT("Furniture/SM_Shelf_Tall"), false}, // As big, but open
	    {TEXT("Plants/SM_Tree_Street_A"), false},  {TEXT("Houses/SM_House_D3_49"), true}};
	for (const TPair<const TCHAR*, bool>& Kind : Pieces)
	{
		FSet Set;
		const UStaticMeshComponent* Piece = Set.Init() ? AddCityPiece(Set.Scope.World, Kind.Key) : nullptr;
		if (!TestNotNull(FString::Printf(TEXT("T-ENG-46 %s"), Kind.Key), Piece))
		{
			return false;
		}
		const TOptional<FVector> Face =
		    FindSolid(Set.Scope.World, Piece, FVector(1500.0, 0.0, 140.0), FVector(-1500.0, 0.0, 140.0));
		if (!TestTrue(FString::Printf(TEXT("T-ENG-46 %s is solid at eye level"), Kind.Key), Face.IsSet()))
		{
			continue;
		}
		// The hero 1.2 m in front of it with their back to it, so that the way to the lens runs straight into it
		const FVector Feet(Face->X + 120.0, Face->Y - 75.0 * 120.0 / 350.0, 0.0);
		TestTrue(FString::Printf(TEXT("T-ENG-46 %s stands between hero and lens"), Kind.Key),
		         FindSolid(Set.Scope.World, Piece, Feet + FVector(0.0, 0.0, 140.0), Feet + FVector(-350.0, 75.0, 158.3))
		             .IsSet());
		Set.Place(Feet, 0.0);
		const FMurimHeroCameraPose& Pose = Set.Camera->GetPose();
		TestEqual(FString::Printf(TEXT("T-ENG-46 %s blocks the lens"), Kind.Key), Pose.bPulledIn, Kind.Value);
		TestTrue(FString::Printf(TEXT("T-ENG-46 %s: lens at %.0f cm"), Kind.Key, Pose.DistanceCm),
		         Kind.Value ? Pose.LensCm.X > Face->X - 1.0 : FMath::IsNearlyEqual(Pose.DistanceCm, 350.0, 0.5));
	}

	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_46_HeroCamera.ini"));
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const FMurimHeroUserSettings Saved = Settings->GetHeroUserSettings();
	UMurimUserSettings::SetPlaytestIniOverrideForTest(TempIni);
	Settings->SetHeroUserSettings(FMurimHeroUserSettings{});
	{
		FSet Set;
		Set.Init();
		Set.Place(FVector::ZeroVector, 0.0);
		Set.Camera->RequestShoulderSwap();
		Set.Settle(1.0);
		TestTrue(TEXT("T-ENG-46 the lens moved to the left"),
		         FMath::IsNearlyEqual(Set.Camera->GetPose().SideOffsetCm, -75.0, 0.5));
		TestTrue(TEXT("T-ENG-46 the side is remembered"), UMurimUserSettings::GetHeroCameraOptions().bLeftShoulder);
		UMurimUserSettings* Reader = NewObject<UMurimUserSettings>();
		Reader->LoadFromConfig(TempIni);
		TestTrue(TEXT("T-ENG-46 and saved"), Reader->GetHeroUserSettings().bLeftShoulder);

		FMinimalViewInfo View;
		Set.Camera->GetCameraView(0.0f, View);
		TestEqual(TEXT("T-ENG-46 lens"), View.FOV, 75.0f);
		TestTrue(TEXT("T-ENG-46 the near plane fits the probe"), View.GetFinalPerspectiveNearClipPlane() <= 8.0f);
		TestTrue(TEXT("T-ENG-46 the vertical angle is held"),
		         View.AspectRatioAxisConstraint.IsSet() &&
		             View.AspectRatioAxisConstraint.GetValue() == AspectRatio_MaintainYFOV);
		FMurimHeroCameraOptions NoBlur;
		NoBlur.bMotionBlur = false;
		Set.Camera->SetOptions(NoBlur);
		TestTrue(TEXT("T-ENG-46 motion blur off"), Set.Camera->PostProcessSettings.bOverride_MotionBlurAmount &&
		                                               Set.Camera->PostProcessSettings.MotionBlurAmount == 0.0f);
	}
#if !UE_BUILD_SHIPPING
	// Exercise ReportDrawnLens, DescribeTouch, and WriteLensStretch with a clean CVar restore.
	if (IConsoleVariable* LensReportVar = IConsoleManager::Get().FindConsoleVariable(TEXT("murim.HeroLensReport")))
	{
		const bool bWasCode = (LensReportVar->GetFlags() & ECVF_SetByMask) == ECVF_SetByCode;
		const int32 SavedLensReport = LensReportVar->GetInt();
		LensReportVar->Set(1, ECVF_SetByCode);
		FSet ReportSet;
		if (TestTrue(TEXT("T-ENG-46 lens report world"), ReportSet.Init()))
		{
			APlayerController* Viewer = ReportSet.Scope.World->SpawnActor<APlayerController>();
			if (Viewer && !Viewer->PlayerCameraManager)
			{
				Viewer->SpawnPlayerCameraManager();
			}
			if (TestTrue(TEXT("T-ENG-46 lens report controller"), Viewer && Viewer->PlayerCameraManager))
			{
				Viewer->Possess(ReportSet.Hero);
				Viewer->SetViewTarget(ReportSet.Hero);
				ReportSet.Place(FVector::ZeroVector, 0.0);
				ReportSet.Camera->StepCamera(Frame60);
				Viewer->PlayerCameraManager->UpdateCamera(static_cast<float>(Frame60));
				const FVector DrawnLoc = Viewer->PlayerCameraManager->GetCameraCacheView().Location;
				FVector SurfaceOffset(0.0, 0.0, 140.0);
				if (UStaticMeshComponent* ProbePost = AddCityPiece(ReportSet.Scope.World, TEXT("Street/SM_Lamp_Post")))
				{
					if (const TOptional<FVector> Surface =
					        FindSolid(ReportSet.Scope.World, ProbePost, FVector(1500.0, 0.0, 140.0),
					                  FVector(-1500.0, 0.0, 140.0)))
					{
						SurfaceOffset = *Surface;
					}
					ProbePost->GetOwner()->Destroy();
				}
				UStaticMeshComponent* TouchPost =
				    AddCityPiece(ReportSet.Scope.World, TEXT("Street/SM_Lamp_Post"),
				                 FTransform(FRotator::ZeroRotator, DrawnLoc - SurfaceOffset));
				if (TestNotNull(TEXT("T-ENG-46 lens report touch piece"), TouchPost))
				{
					TestTrue(TEXT("T-ENG-46 lens report piece overlaps drawn lens"),
					         IsDrawnWithin(ReportSet.Scope.World, DrawnLoc, PictureCornerCm));
					++GFrameCounter;
					ReportSet.Camera->StepCamera(Frame60);
					Viewer->PlayerCameraManager->UpdateCamera(static_cast<float>(Frame60));
					++GFrameCounter;
					ReportSet.Camera->StepCamera(Frame60);
					TouchPost->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					Viewer->PlayerCameraManager->UpdateCamera(static_cast<float>(Frame60));
					++GFrameCounter;
					ReportSet.Camera->StepCamera(Frame60);
					TestTrue(TEXT("T-ENG-46 lens report preserves valid pose"),
					         ReportSet.Camera->GetPose().DistanceCm > 100.0);
				}
				Viewer->UnPossess();
				Viewer->Destroy();
			}
		}
		LensReportVar->Set(SavedLensReport, ECVF_SetByCode);
		if (!bWasCode)
		{
			LensReportVar->Unset(ECVF_SetByCode);
		}
	}
#endif
	Settings->SetHeroUserSettings(Saved);
	UMurimUserSettings::ClearPlaytestIniOverrideForTest();
	IFileManager::Get().Delete(*TempIni, false, true);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraEnvelopeAndRollbackTest,
                                 "MurimGame.Runtime.HeroCamera.OpenEnvelopeMatchesSubstepsAndRollback",
                                 MurimHeroCameraRuntimeTest::Flags)
bool FMurimHeroCameraEnvelopeAndRollbackTest::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraRuntimeTest;
	constexpr double Dt30 = 1.0 / 30.0;
	constexpr double Dt120 = 1.0 / 120.0; // LooksPerSec == 120 -> single substep, always bypasses TryStepOpenEnvelope.

	// 1. Open-air 30 Hz multi-substep (exercises TryStepOpenEnvelope) must match four 120 Hz single-substep updates.
	FSet Fast;
	FSet Ref;
	if (!TestTrue(TEXT("Fast world ready"), Fast.Init()) || !TestTrue(TEXT("Ref world ready"), Ref.Init()))
	{
		return false;
	}
	Fast.Place(FVector(0.0, 0.0, 0.0), 0.0);
	Ref.Place(FVector(0.0, 0.0, 0.0), 0.0);
	for (int32 Step = 1; Step <= 20; ++Step)
	{
		const double PrevX = (Step - 1) * 20.0;
		const double NextX = Step * 20.0;
		Fast.Hero->SetActorLocation(FVector(NextX, 0.0, 90.0));
		Fast.Camera->AddLookCounts(6.0, 1.5);
		Fast.Camera->StepCamera(Dt30);

		for (int32 Sub = 1; Sub <= 4; ++Sub)
		{
			const double SubX = FMath::Lerp(PrevX, NextX, static_cast<double>(Sub) / 4.0);
			Ref.Hero->SetActorLocation(FVector(SubX, 0.0, 90.0));
			Ref.Camera->AddLookCounts(1.5, 0.375);
			Ref.Camera->StepCamera(Dt120);
		}
	}
	const FMurimHeroCameraPose& FastOpen = Fast.Camera->GetPose();
	const FMurimHeroCameraPose& RefOpen = Ref.Camera->GetPose();
	TestTrue(TEXT("30 Hz open-air path actually exercised TryStepOpenEnvelope"),
	         Fast.Camera->GetOpenEnvelopeHitCount() > 0);
	TestEqual(TEXT("120 Hz reference path never uses TryStepOpenEnvelope"), Ref.Camera->GetOpenEnvelopeHitCount(), 0);
	TestFalse(TEXT("Open-air envelope stays unpulled"), FastOpen.bPulledIn);
	TestTrue(TEXT("Open-air envelope matches 120 Hz single-substeps within 1 cm"),
	         FVector::Dist(Vec(FastOpen.LensCm), Vec(RefOpen.LensCm)) < 1.0);
	TestTrue(TEXT("Open-air envelope yaw matches 120 Hz single-substeps"),
	         FMath::Abs(FastOpen.YawDeg - RefOpen.YawDeg) < 0.05);

	// 2. Establish an open unpulled frame first, then introduce a wall behind the hero to force a real envelope rollback.
	FSet WallFast;
	FSet WallRef;
	if (!TestTrue(TEXT("WallFast world ready"), WallFast.Init()) ||
	    !TestTrue(TEXT("WallRef world ready"), WallRef.Init()))
	{
		return false;
	}
	WallFast.Place(FVector(0.0, 0.0, 0.0), 0.0);
	WallRef.Place(FVector(0.0, 0.0, 0.0), 0.0);
	for (int32 OpenStep = 0; OpenStep < 2; ++OpenStep)
	{
		WallFast.Camera->AddLookCounts(4.0, 0.0);
		WallFast.Camera->StepCamera(Dt30);
		for (int32 Sub = 0; Sub < 4; ++Sub)
		{
			WallRef.Camera->AddLookCounts(1.0, 0.0);
			WallRef.Camera->StepCamera(Dt120);
		}
	}
	TestFalse(TEXT("Wall test starts in open air (not pulled in)"), WallFast.Camera->GetPose().bPulledIn);
	TestTrue(TEXT("Wall test exercises envelope before wall appears"), WallFast.Camera->GetOpenEnvelopeHitCount() > 0);

	// Now spawn a wall inside the camera reach behind the hero so the next 30 Hz frame enters TryStepOpenEnvelope and
	// rolls back (including FrameCache) to the substep loop.
	WallFast.Box(FVector(-140.0, 0.0, 150.0), FVector(20.0, 500.0, 200.0));
	WallRef.Box(FVector(-140.0, 0.0, 150.0), FVector(20.0, 500.0, 200.0));
	for (int32 Step = 0; Step < 10; ++Step)
	{
		WallFast.Camera->AddLookCounts(4.0, 0.0);
		WallFast.Camera->StepCamera(Dt30);
		for (int32 Sub = 0; Sub < 4; ++Sub)
		{
			WallRef.Camera->AddLookCounts(1.0, 0.0);
			WallRef.Camera->StepCamera(Dt120);
		}
	}
	const FMurimHeroCameraPose& FastWall = WallFast.Camera->GetPose();
	const FMurimHeroCameraPose& RefWall = WallRef.Camera->GetPose();
	TestTrue(TEXT("Wall entering open envelope actually triggered rollback"),
	         WallFast.Camera->GetOpenEnvelopeRollbackCount() > 0);
	TestEqual(TEXT("120 Hz reference never uses envelope or rollback"),
	          WallRef.Camera->GetOpenEnvelopeHitCount() + WallRef.Camera->GetOpenEnvelopeRollbackCount(), 0);
	TestTrue(TEXT("Wall triggers pull-in after envelope rollback"), FastWall.bPulledIn && RefWall.bPulledIn);
	TestTrue(TEXT("Envelope rollback pose matches 120 Hz single-substeps"),
	         FVector::Dist(Vec(FastWall.LensCm), Vec(RefWall.LensCm)) < 0.5);
	return !HasAnyErrors();
}

#endif
