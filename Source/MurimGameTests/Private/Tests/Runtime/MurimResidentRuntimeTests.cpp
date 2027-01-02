#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Algo/Find.h"
#include "Animation/AnimSequence.h"
#include "Animation/MorphTarget.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimPlayerController.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "EngineUtils.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "Hero/MurimHeroSurface.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentData.h"
#include "Residents/MurimResidentDev.h"
#include "Residents/MurimResidentLook.h"
#include "Residents/MurimResidentSubsystem.h"
#include "Tests/Runtime/MurimResidentTestCity.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "World/MurimDoorActor.h"
#if WITH_EDITOR
#include "SkinnedAssetCompiler.h"
#include "StaticMeshCompiler.h"
#endif

/** The standing residents in the engine (v0.4.0): data, real meshes, attention and the city itself. */
namespace MurimResidentRuntime
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
constexpr int32 CastSize = FMurimResidentsConfig::CastSize;
constexpr double Dt = 1.0 / 60.0;

/** A file that is gone again after the test. */
struct FTempData
{
	explicit FTempData(const FString& Text)
	    : Path(FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                           FString::Printf(TEXT("Residents_%s.json"), *FGuid::NewGuid().ToString())))
	{
		FFileHelper::SaveStringToFile(Text, *Path);
	}
	~FTempData()
	{
		IFileManager::Get().Delete(*Path, false, true);
	}
	FString Path;
};

FString RowText(const FMurimResidentSpec& R)
{
	const auto Place = [](const FMurimVec3& V) { return FString::Printf(TEXT("[%f,%f,%f]"), V.X, V.Y, V.Z); };
	const FMurimResidentLookLimits& Look = R.Eyes.Look;
	return FString::Printf(TEXT("{\"id\":%d,\"key\":\"%s\",\"district\":\"%s\",\"place\":\"Test\",\"feetCm\":%s,"
	                            "\"yawDeg\":%f,\"eyes\":{\"leftCm\":%s,\"rightCm\":%s,\"lookDeg\":{\"in\":%f,"
	                            "\"out\":%f,\"up\":%f,\"down\":%f}},\"contactShadow\":true}"),
	                       R.Id, *R.Key, *R.District, *Place(R.FeetCm), R.YawDeg, *Place(R.Eyes.LeftCm),
	                       *Place(R.Eyes.RightCm), Look.InDeg, Look.OutDeg, Look.UpDeg, Look.DownDeg);
}

/** With TimesText the people look and rest in a rhythm of the test's own. */
FString CastText(const TArray<FMurimResidentSpec>& Cast,
                 const TCHAR* TimesText = TEXT("\"lookSec\":[2.5,5.0],\"restSec\":[6.0,14.0]"))
{
	TArray<FString> Rows;
	for (const FMurimResidentSpec& Resident : Cast)
	{
		Rows.Add(RowText(Resident));
	}
	return FString::Printf(TEXT("{\"schemaVersion\":1,\"attention\":{\"noticeCm\":800,\"halfViewDeg\":75,"
	                            "\"maxLookers\":3,%s},\"residents\":[%s]}"),
	                       TimesText, *FString::Join(Rows, TEXT(",")));
}

/** Everybody from the shipped file, or nobody. */
TArray<FMurimResidentSpec> ShippedCast()
{
	FMurimResidentsConfig Config;
	FMurimResidentData::Load(Config);
	return Config.Residents;
}

/** An empty street with a session, a hero and a floor at height 0. */
struct FStreet
{
	FMurimScopedTestWorld Scope{false, AMurimGameMode::StaticClass()};
	UWorld* World = nullptr;
	AMurimGameMode* Mode = nullptr;
	UMurimResidentSubsystem* Cast = nullptr;
	AMurimHeroCharacter* Hero = nullptr;

	FStreet()
	{
		World = Scope.World;
		if (!World)
		{
			return;
		}
		FActorSpawnParameters Spawn;
		Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AMurimPlayerController* Controller = World->SpawnActor<AMurimPlayerController>(
		    AMurimPlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, Spawn);
		Controller->SetAsLocalPlayerController();
		World->InitializeActorsForPlay(FURL());
		World->BeginPlay();
		Mode = World->GetAuthGameMode<AMurimGameMode>();
		Cast = World->GetSubsystem<UMurimResidentSubsystem>();
		AddBox(FVector(0.0, 0.0, -50.0), FVector(6000.0, 6000.0, 50.0));
		if (Mode)
		{
			Mode->SetPlayMode(EMurimPlayMode::Hero);
			Mode->StartNewSession();
			Hero = Mode->GetHero();
		}
		if (Hero)
		{
			Hero->SetSurroundings(OpenGround());
		}
	}

	static FMurimShuangjinBoundsConfig OpenGround()
	{
		FMurimShuangjinBoundsConfig Out;
		Out.WaterSurfaceZCm = -5000.0;
		return Out;
	}

	bool IsReady() const
	{
		return World && Mode && Cast && Hero;
	}

	AActor* AddBox(const FVector& Centre, const FVector& Half) const
	{
		AActor* Holder = World->SpawnActor<AActor>();
		UBoxComponent* Box = NewObject<UBoxComponent>(Holder);
		Box->InitBoxExtent(Half);
		Box->SetCollisionObjectType(ECC_WorldStatic);
		Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Box->SetCollisionResponseToAllChannels(ECR_Block);
		Holder->SetRootComponent(Box);
		Box->SetWorldLocation(Centre);
		Box->RegisterComponent();
		return Holder;
	}

	void Summon(const FString& Text) const
	{
		const FTempData Data(Text);
		Cast->SummonCast(Data.Path);
		Cast->FinishCast();
	}

	/** The cast alone, for this long. */
	template <typename TEach>
	void Watch(double Seconds, TEach&& Each, double StepSec = Dt) const
	{
		for (double Now = 0.0; Now < Seconds; Now += StepSec)
		{
			Cast->Tick(static_cast<float>(StepSec));
			Each();
		}
	}

	void StepHero(const FMurimHeroIntent& Intent) const
	{
		Hero->SetIntent(Intent);
		UMurimHeroMovementComponent* Legs = Hero->GetHeroMovement();
		Legs->TickComponent(static_cast<float>(Dt), LEVELTICK_All, &Legs->PrimaryComponentTick);
		Hero->Tick(static_cast<float>(Dt));
	}

	/** The editor holds a walking character up for the first second of a world. */
	void Settle() const
	{
		for (int32 Frame = 0; Frame < 14; ++Frame)
		{
			++GFrameCounter;
			World->Tick(ELevelTick::LEVELTICK_All, 0.09f);
		}
	}
};

/** Poses a body at once, as the engine does when it is drawn. */
void Pose(AMurimResidentActor& Person, double Seconds)
{
	Person.GetMesh()->TickAnimation(static_cast<float>(Seconds), false);
	Person.GetMesh()->RefreshBoneTransforms();
}

/** Brings in one real person, or says plainly that their assets are missing. */
AMurimResidentActor* StandUp(FAutomationTestBase& Test, const FStreet& Street, FMurimResidentSpec Resident)
{
	const FString MeshPath = FMurimResidentData::MeshPath(Resident);
	const FString StancePath = FMurimResidentData::StancePath(Resident);
	USkeletalMesh* Shape = FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(MeshPath))
	                           ? LoadObject<USkeletalMesh>(nullptr, *MeshPath)
	                           : nullptr;
	UAnimSequence* Stance = FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(StancePath))
	                            ? LoadObject<UAnimSequence>(nullptr, *StancePath)
	                            : nullptr;
	if (!Shape || !Stance)
	{
		Test.AddError(FString::Printf(TEXT("%s has no imported %s, nothing was checked"),
		                              *FMurimResidentsConfig::NameOf(Resident.Id), Shape ? TEXT("stance") : TEXT("mesh")));
		return nullptr;
	}
#if WITH_EDITOR
	FSkinnedAssetCompilingManager::Get().FinishCompilation({Shape});
#endif
	AMurimResidentActor* Person = Street.World->SpawnActor<AMurimResidentActor>(FVector::ZeroVector, FRotator::ZeroRotator);
	Resident.FeetCm = FMurimVec3{};
	Resident.YawDeg = 0.0;
	Person->Become(Resident, Shape, Stance);
	return Person;
}

struct FHoldFace
{
	FHoldFace(double Blink, double YawDeg, double PitchDeg)
	{
		MurimResidentDev::SetFace({true, Blink, YawDeg, PitchDeg});
	}
	~FHoldFace()
	{
		MurimResidentDev::Reset();
	}
};

FName ShapeName(const TCHAR* What, bool bLeft)
{
	return FName(*(FString(What) + (bLeft ? TEXT("Left") : TEXT("Right"))));
}

/** Where a face shape at full weight takes the points of the mesh. */
TMap<uint32, FVector> MovesOf(const USkeletalMesh& Mesh, FName Shape, int32 Lod)
{
	TMap<uint32, FVector> Out;
	const UMorphTarget* Morph = Mesh.FindMorphTarget(Shape);
	if (Morph)
	{
		for (FMorphTargetDeltaIterator It = Morph->GetDeltaIteratorForLOD(Lod); !It.AtEnd(); ++It)
		{
			Out.Add(It->SourceIdx, FVector(It->PositionDelta));
		}
	}
	return Out;
}

/**
 * The pupil as it is drawn: the points of the eyeball nearest to its axis, moved by the shapes at the weights that are
 * really set, and carried by the head. It uses none of the runtime's own eye sums.
 */
struct FPupil
{
	FVector CentreCm = FVector::ZeroVector;
	TArray<FVector> Points;
	TArray<FVector> Moves[4];
	FName Shapes[4];

	FPupil(const USkeletalMesh& Mesh, const FMurimResidentEyes& Eyes, bool bLeft)
	{
		const FMurimVec3& At = bLeft ? Eyes.LeftCm : Eyes.RightCm;
		CentreCm = FVector(At.X, At.Y, At.Z);
		const TCHAR* const Names[] = {TEXT("eyeLookIn"), TEXT("eyeLookOut"), TEXT("eyeLookUp"), TEXT("eyeLookDown")};
		TMap<uint32, FVector> All[4];
		for (int32 Index = 0; Index < 4; ++Index)
		{
			Shapes[Index] = ShapeName(Names[Index], bLeft);
			All[Index] = MovesOf(Mesh, Shapes[Index], 0);
		}
		const FSkeletalMeshLODRenderData& Lod = Mesh.GetResourceForRendering()->LODRenderData[0];
		for (const FSkelMeshRenderSection& Section : Lod.RenderSections)
		{
			if (Mesh.GetMaterials()[Section.MaterialIndex].MaterialSlotName != TEXT("M_SJ2_Eye"))
			{
				continue;
			}
			for (uint32 Index = Section.BaseVertexIndex; Index < Section.BaseVertexIndex + Section.NumVertices; ++Index)
			{
				const FVector Point(Lod.StaticVertexBuffers.PositionVertexBuffer.VertexPosition(Index));
				const FVector Way = (Point - CentreCm).GetSafeNormal();
				if (FVector::Dist(Point, CentreCm) < 3.0 && Way.Y > FMath::Cos(FMath::DegreesToRadians(5.0)))
				{
					Points.Add(Point);
					for (int32 Shape = 0; Shape < 4; ++Shape)
					{
						Moves[Shape].Add(All[Shape].FindRef(Index));
					}
				}
			}
		}
	}

	/** The way it points in the bind pose with these weights. */
	FVector Way(const USkeletalMeshComponent& Mesh) const
	{
		FVector Sum = FVector::ZeroVector;
		for (int32 Point = 0; Point < Points.Num(); ++Point)
		{
			FVector At = Points[Point] - CentreCm;
			for (int32 Shape = 0; Shape < 4; ++Shape)
			{
				At += Moves[Shape][Point] * Mesh.GetMorphTarget(Shapes[Shape]);
			}
			Sum += At;
		}
		return Sum.GetSafeNormal();
	}
};

/** Takes points of the bind pose to where the drawn head has them in the world. */
FTransform HeadCarry(const USkeletalMeshComponent& Mesh)
{
	const FReferenceSkeleton& Joints = Mesh.GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 Head = Joints.FindBoneIndex(TEXT("head"));
	const FTransform Bind(Mesh.GetSkeletalMeshAsset()->GetComposedRefPoseMatrix(Head));
	return Bind.Inverse() * Mesh.GetBoneTransform(Head);
}

double AngleBetween(const FVector& A, const FVector& B)
{
	return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(A.GetSafeNormal() | B.GetSafeNormal(), -1.0, 1.0)));
}
} // namespace MurimResidentRuntime

// --- Data ----------------------------------------------------------------------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentDataTest, "MurimGame.Runtime.Residents.T_ENG_60_Data",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentDataTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const TArray<FMurimResidentSpec> Shipped = ShippedCast();
	TestEqual(TEXT("T-ENG-60 the shipped file has all 24"), Shipped.Num(), CastSize);
	if (Shipped.Num() != CastSize)
	{
		return false;
	}
	const FString Sound = CastText(Shipped);
	const TCHAR* const Row7 = TEXT("\"id\":7,");
	struct FCase
	{
		const TCHAR* Name;
		FString Text;
		int32 Stands;
	};
	const FCase Cases[] = {
	    {TEXT("malformed"), Sound.LeftChop(5), 0},
	    {TEXT("empty"), FString(), 0},
	    {TEXT("another schema"), Sound.Replace(TEXT("\"schemaVersion\":1"), TEXT("\"schemaVersion\":2")), 0},
	    {TEXT("over 64 KiB"), Sound + FString::ChrN(70000, TEXT(' ')), 0},
	    {TEXT("no residents"), TEXT("{\"schemaVersion\":1}"), 0},
	    {TEXT("text for a number"), Sound.Replace(Row7, TEXT("\"id\":\"7\",")), CastSize - 1},
	    {TEXT("twice the same"), Sound.Replace(TEXT("\"id\":8,\"key\":\"Cook\""), TEXT("\"id\":7,\"key\":\"Dyer\"")),
	     CastSize - 1},
	    {TEXT("strange attention"), Sound.Replace(TEXT("\"maxLookers\":3"), TEXT("\"maxLookers\":9")), CastSize},
	};
	AddExpectedMessagePlain(TEXT("Config 'Residents.json'"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, UE_ARRAY_COUNT(Cases) + 1);
	for (const FCase& Case : Cases)
	{
		const FTempData Data(Case.Text);
		FMurimResidentsConfig Config;
		const bool bLoaded = FMurimResidentData::Load(Config, Data.Path);
		TestTrue(FString::Printf(TEXT("T-ENG-60 %s leaves %d"), Case.Name, Case.Stands),
		         Config.Residents.Num() == Case.Stands && bLoaded == (Case.Stands > 0) &&
		             Config.Attention.MaxLookers == 3);
	}
	FMurimResidentsConfig Config;
	TestFalse(TEXT("T-ENG-60 a missing file is refused"),
	          FMurimResidentData::Load(Config, FPaths::ProjectSavedDir() / TEXT("Automation/none.json")));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentFaultNameTest, "MurimGame.Runtime.Residents.T_ENG_60_FaultNames",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentFaultNameTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const TArray<FMurimResidentSpec> Shipped = ShippedCast();
	if (!TestEqual(TEXT("T-ENG-60 the shipped file has all 24"), Shipped.Num(), CastSize))
	{
		return false;
	}
	const FString Row = RowText(Shipped[6]);
	for (const TCHAR* Field : {TEXT("eyes"), TEXT("feetCm"), TEXT("lookDeg"), TEXT("yawDeg")})
	{
		AddExpectedMessagePlain(FString(TEXT("07 Dyer: ")) + Field, ELogVerbosity::Warning,
		                        EAutomationExpectedMessageFlags::Contains, 1);
		const FString Broken = Row.Replace(*FString::Printf(TEXT("\"%s\":"), Field), TEXT("\"gone\":"));
		const FTempData Data(CastText(Shipped).Replace(*Row, *Broken));
		FMurimResidentsConfig Config;
		TestTrue(TEXT("T-ENG-60 the other 23 stand"),
		         FMurimResidentData::Load(Config, Data.Path) && Config.Residents.Num() == CastSize - 1);
	}
	return !HasAnyErrors();
}

// --- Real people ---------------------------------------------------------------------------------------------------

namespace MurimResidentRuntime
{
constexpr float ShutWeight = 1.12f; // A little past the delivered shape

/** What the eye materials read as Shut. */
float ShutSlotOf(const USkeletalMeshComponent& Mesh)
{
	const TArray<float>& Slots = Mesh.GetCustomPrimitiveData().Data;
	return Slots.IsValidIndex(1) ? Slots[1] : 0.0f;
}

void CheckLid(FAutomationTestBase& Test, const AMurimResidentActor& Person, bool bLeft, int32 Lod)
{
	const USkeletalMesh& Mesh = *Person.GetMesh()->GetSkeletalMeshAsset();
	const FMurimResidentEyes& Eyes = Person.GetResident().Eyes;
	const FMurimVec3& Mine = bLeft ? Eyes.LeftCm : Eyes.RightCm;
	const FVector Centre(Mine.X, Mine.Y, Mine.Z);
	const double Middle = 0.5 * (Eyes.LeftCm.X + Eyes.RightCm.X);
	const FPositionVertexBuffer& Points =
	    Mesh.GetResourceForRendering()->LODRenderData[Lod].StaticVertexBuffers.PositionVertexBuffer;
	double Down = 0.0;
	double WrongSide = 0.0;
	for (const TPair<uint32, FVector>& Move : MovesOf(Mesh, ShapeName(TEXT("eyeBlink"), bLeft), Lod))
	{
		const FVector At(Points.VertexPosition(Move.Key));
		const bool bOther = (At.X > Middle + 1.0) != bLeft && FMath::Abs(At.X - Middle) > 1.0;
		WrongSide = bOther ? FMath::Max(WrongSide, Move.Value.Size()) : WrongSide;
		Down = FVector::Dist(At, Centre) < 3.5 ? FMath::Max(Down, -Move.Value.Z) : Down;
	}
	const FString Who = FString::Printf(TEXT("T-ENG-62 %s LOD%d %s"), *FMurimResidentsConfig::NameOf(Person.GetResident().Id),
	                                    Lod, bLeft ? TEXT("left") : TEXT("right"));
	Test.TestTrue(FString::Printf(TEXT("%s lid comes down %.2f cm"), *Who, Down), Down > 0.4 && Down < 2.5);
	Test.TestTrue(FString::Printf(TEXT("%s lid moves its own side only (%.3f cm)"), *Who, WrongSide), WrongSide < 0.05);
}

void CheckBlinking(FAutomationTestBase& Test, AMurimResidentActor& Person)
{
	USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const FString Who = TEXT("T-ENG-62 ") + FMurimResidentsConfig::NameOf(Person.GetResident().Id);
	const FName Left(TEXT("eyeBlinkLeft"));
	const FName Right(TEXT("eyeBlinkRight"));
	// The renderer must never meet this mesh without a shape in use, or it may lose the buffer of the first one
	bool bInUse = !Mesh.ActiveMorphTargets.IsEmpty();
	{
		const FHoldFace Ahead(0.0, 0.0, 0.0);
		Pose(Person, Dt);
		bInUse &= !Mesh.ActiveMorphTargets.IsEmpty();
	}
	{
		const FHoldFace Shut(1.0, 0.0, 0.0);
		Pose(Person, Dt);
		Test.TestTrue(Who + TEXT(" both lids are pressed shut in the pose"),
		              FMath::IsNearlyEqual(Mesh.GetMorphTarget(Left), ShutWeight, 1.0e-4f) &&
		                  FMath::IsNearlyEqual(Mesh.GetMorphTarget(Right), ShutWeight, 1.0e-4f) && ShutSlotOf(Mesh) == 1.0f);
		MurimResidentDev::SetFace({true, 0.5, 0.0, 0.0});
		Pose(Person, Dt);
		Test.TestTrue(Who + TEXT(" half shut stays half shut"),
		              Mesh.GetMorphTarget(Left) == 0.5f && ShutSlotOf(Mesh) == 0.5f);
		MurimResidentDev::SetFace({true, 0.0, 0.0, 0.0});
		Pose(Person, Dt);
		Test.TestTrue(Who + TEXT(" an open eye has its whole film"), ShutSlotOf(Mesh) == 0.0f);
	}
	int32 Shuts = 0;
	bool bFilm = true;
	bool bWasShut = false;
	constexpr double Seconds = 30.0;
	for (double Now = 0.0; Now < Seconds; Now += 1.0 / 30.0)
	{
		Pose(Person, 1.0 / 30.0);
		const float Lid = Mesh.GetMorphTarget(Left);
		const bool bShut = FMath::IsNearlyEqual(Lid, ShutWeight, 1.0e-4f);
		Shuts += bShut && !bWasShut ? 1 : 0;
		bWasShut = bShut;
		bFilm &= FMath::Abs(ShutSlotOf(Mesh) - FMath::Min(Lid, 1.0f)) < 0.13f;
		bInUse &= !Mesh.ActiveMorphTargets.IsEmpty();
	}
	Test.TestTrue(Who + TEXT(" the film goes with the lid"), bFilm);
	Test.TestTrue(Who + TEXT(" always has a face shape in use, from the first moment"), bInUse);
	Test.TestTrue(FString::Printf(TEXT("%s blinks %d times in 30 s"), *Who, Shuts), Shuts >= 3 && Shuts <= 13);
	for (const int32 Lod : {0, 1})
	{
		CheckLid(Test, Person, true, Lod);
		CheckLid(Test, Person, false, Lod);
	}
}
} // namespace MurimResidentRuntime

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLidsTest, "MurimGame.Runtime.Residents.T_ENG_62_Lids",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentLidsTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	const TArray<FMurimResidentSpec> Shipped = ShippedCast();
	if (!TestTrue(TEXT("T-ENG-62 street and data"), Street.IsReady() && Shipped.Num() == CastSize))
	{
		return false;
	}
	for (const FMurimResidentSpec& Resident : Shipped)
	{
		if (AMurimResidentActor* Person = StandUp(*this, Street, Resident))
		{
			CheckBlinking(*this, *Person);
			Person->Destroy();
		}
	}
	return !HasAnyErrors();
}

namespace MurimResidentRuntime
{
/** Turning the head must not stir hands or feet. */
void CheckStance(FAutomationTestBase& Test, AMurimResidentActor& Person)
{
	USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const FName Joints[] = {TEXT("hand_l"), TEXT("hand_r"), TEXT("foot_l"), TEXT("foot_r"), TEXT("spine_05")};
	FTransform Before[UE_ARRAY_COUNT(Joints)];
	FQuat HeadBefore;
	{
		const FHoldFace Ahead(0.0, 0.0, 0.0);
		Pose(Person, 0.0);
		HeadBefore = Mesh.GetBoneTransform(Mesh.GetBoneIndex(TEXT("head"))).GetRotation();
		for (int32 Index = 0; Index < UE_ARRAY_COUNT(Joints); ++Index)
		{
			Before[Index] = Mesh.GetBoneTransform(Mesh.GetBoneIndex(Joints[Index]));
		}
	}
	const FHoldFace Aside(0.0, 60.0, 10.0);
	Pose(Person, 0.0);
	double Moved = 0.0;
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(Joints); ++Index)
	{
		Moved = FMath::Max(Moved, FVector::Dist(Before[Index].GetLocation(),
		                                        Mesh.GetBoneTransform(Mesh.GetBoneIndex(Joints[Index])).GetLocation()));
	}
	const double Turned = FMath::RadiansToDegrees(
	    HeadBefore.AngularDistance(Mesh.GetBoneTransform(Mesh.GetBoneIndex(TEXT("head"))).GetRotation()));
	const FString Who = TEXT("T-ENG-63 ") + FMurimResidentsConfig::NameOf(Person.GetResident().Id);
	Test.TestTrue(FString::Printf(TEXT("%s head turned %.0f deg, hands and feet moved %.4f cm"), *Who, Turned, Moved),
	              Turned > 15.0 && Moved < 0.001);
	const FTransform Chest = Mesh.GetBoneTransform(Mesh.GetBoneIndex(TEXT("spine_05")));
	Pose(Person, 1.0);
	Test.TestTrue(Who + TEXT(" the body holds still with a held face"),
	              Mesh.GetBoneTransform(Mesh.GetBoneIndex(TEXT("spine_05"))).Equals(Chest, 0.0));
}

/** Lets the person look at a place for a while and measures the pupils against it. Between blinks. */
void CheckAim(FAutomationTestBase& Test, AMurimResidentActor& Person, const FPupil (&Pupils)[2], const FVector& Place)
{
	USkeletalMeshComponent& Mesh = *Person.GetMesh();
	Person.GetAnim()->LookAt(Place);
	double Worst = 0.0;
	int32 Counted = 0;
	for (int32 Frame = 0; Frame < 120; ++Frame)
	{
		Pose(Person, Dt);
		if (Frame < 90 || !Person.GetAnim()->GetGaze().bFollowsTarget)
		{
			continue;
		}
		++Counted;
		const FTransform Carry = HeadCarry(Mesh);
		for (const FPupil& Pupil : Pupils)
		{
			const FVector From = Carry.TransformPosition(Pupil.CentreCm);
			Worst = FMath::Max(Worst, AngleBetween(Carry.TransformVector(Pupil.Way(Mesh)), Place - From));
		}
	}
	const FMurimResidentFace& Face = Person.GetAnim()->GetFace();
	Test.AddInfo(FString::Printf(TEXT("AIM %d %.0f cm %.3f deg"), Person.GetResident().Id, Place.Size2D(), Worst));
	Test.TestTrue(FString::Printf(TEXT("T-ENG-63 %s, head bent %.0f and %.0f deg by the stance, sees (%.0f, %.0f, %.0f) "
	                                   "within %.2f deg in %d frames"),
	                              *FMurimResidentsConfig::NameOf(Person.GetResident().Id), Face.StanceYawDeg,
	                              Face.StancePitchDeg, Place.X, Place.Y, Place.Z, Worst, Counted),
	              Counted == 30 && Worst < 1.5);
}
} // namespace MurimResidentRuntime

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentAimTest, "MurimGame.Runtime.Residents.T_ENG_63_Aim",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentAimTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	const TArray<FMurimResidentSpec> Shipped = ShippedCast();
	if (!TestTrue(TEXT("T-ENG-63 street and data"), Street.IsReady() && Shipped.Num() == CastSize))
	{
		return false;
	}
	for (const FMurimResidentSpec& Resident : Shipped)
	{
		AMurimResidentActor* Person = StandUp(*this, Street, Resident);
		if (!Person)
		{
			continue;
		}
		const USkeletalMesh& Mesh = *Person->GetMesh()->GetSkeletalMeshAsset();
		const FPupil Pupils[] = {FPupil(Mesh, Resident.Eyes, true), FPupil(Mesh, Resident.Eyes, false)};
		TestTrue(TEXT("T-ENG-63 both pupils are found"), Pupils[0].Points.Num() > 0 && Pupils[1].Points.Num() > 0);
		// The hero's eyes ahead, to either side, near and at the end of their notice
		const double Stance = Person->GetAnim()->GetFace().StanceYawDeg;
		for (const FVector2D& AwayAndDeg : {FVector2D(300.0, 0.0), FVector2D(250.0, -45.0), FVector2D(250.0, 45.0),
		                                    FVector2D(100.0, 15.0), FVector2D(790.0, 25.0)})
		{
			const FVector Way = FRotator(0.0, Stance + AwayAndDeg.Y, 0.0).Vector();
			CheckAim(*this, *Person, Pupils, Way * AwayAndDeg.X + FVector(0.0, 0.0, 157.0));
		}
		CheckStance(*this, *Person);
		Person->Destroy();
	}
	return !HasAnyErrors();
}

namespace MurimResidentRuntime
{
/** The engine's own rule at the shoulder camera's lens: the first level whose size is above the drawn one. */
int32 LevelAt(const USkeletalMesh& Mesh, double RadiusCm, double DistanceCm, int32 Now)
{
	const double HalfWidth = FMath::Tan(FMath::DegreesToRadians(37.5));
	const double Size = 2.0 * RadiusCm / DistanceCm * FMath::Max(0.5 / HalfWidth, 0.5 * 16.0 / 9.0 / HalfWidth);
	for (int32 Level = Mesh.GetLODNum() - 1; Level > 0; --Level)
	{
		const FSkeletalMeshLODInfo& Info = *Mesh.GetLODInfo(Level);
		if (Info.ScreenSize.Default + (Level <= Now ? Info.LODHysteresis : 0.0f) > Size)
		{
			return Level;
		}
	}
	return 0;
}

/** Where a person's levels change. Everybody shares one pair, except where a reduced mesh visibly loses something. */
struct FSwitch
{
	int32 Id;
	double FirstCm;
	double SecondCm;
};
constexpr FSwitch UsualSwitch{0, 800.0, 1600.0};
constexpr FSwitch OwnSwitches[] = {
    {3, 1600.0, 2400.0}, // Shipwright
    {24, 800.0, 3200.0}, // Watchman
};

FSwitch SwitchOf(int32 Id)
{
	const FSwitch* Own = Algo::FindBy(OwnSwitches, Id, &FSwitch::Id);
	return Own ? *Own : UsualSwitch;
}

void CheckLevels(FAutomationTestBase& Test, const AMurimResidentActor& Person)
{
	const USkeletalMesh& Mesh = *Person.GetMesh()->GetSkeletalMeshAsset();
	const double Radius = Person.GetMesh()->Bounds.SphereRadius;
	const FString Who = TEXT("T-ENG-65 ") + FMurimResidentsConfig::NameOf(Person.GetResident().Id);
	if (!Test.TestEqual(Who + TEXT(" has three levels"), Mesh.GetLODNum(), 3))
	{
		return;
	}
	double Out[3] = {};
	double Back[3] = {};
	int32 Now = 0;
	for (double Cm = 300.0; Cm < 4000.0; Cm += 1.0)
	{
		const int32 Next = LevelAt(Mesh, Radius, Cm, Now);
		Out[Next] = Next != Now ? Cm : Out[Next];
		Now = Next;
	}
	for (double Cm = 4000.0; Cm > 300.0; Cm -= 1.0)
	{
		const int32 Next = LevelAt(Mesh, Radius, Cm, Now);
		Back[Now] = Next != Now ? Cm : Back[Now];
		Now = Next;
	}
	const FSwitch Wanted = SwitchOf(Person.GetResident().Id);
	const auto IsNear = [](double Cm, double WantedCm) { return FMath::Abs(Cm - WantedCm) <= 0.05 * WantedCm; };
	Test.TestTrue(FString::Printf(TEXT("%s changes at %.0f and %.0f cm, back at %.0f and %.0f cm, wanted %.0f and %.0f cm"), *Who,
	                              Out[1], Out[2], Back[1], Back[2], Wanted.FirstCm, Wanted.SecondCm),
	              IsNear(Out[1], Wanted.FirstCm) && IsNear(Out[2], Wanted.SecondCm) && IsNear(Back[1], Wanted.FirstCm) &&
	                  IsNear(Back[2], Wanted.SecondCm));
	for (const TCHAR* Shape : {TEXT("eyeBlink"), TEXT("eyeLookIn"), TEXT("eyeLookOut"), TEXT("eyeLookUp"), TEXT("eyeLookDown")})
	{
		for (const bool bLeft : {true, false})
		{
			const UMorphTarget* Morph = Mesh.FindMorphTarget(ShapeName(Shape, bLeft));
			Test.TestTrue(FString::Printf(TEXT("%s has %s in the first two levels"), *Who, *ShapeName(Shape, bLeft).ToString()),
			              Morph && Morph->HasDataForLOD(0) && Morph->HasDataForLOD(1));
		}
	}
}

/** Nothing of the drawn body may stand out of the box that decides whether it is drawn. */
void CheckBounds(FAutomationTestBase& Test, AMurimResidentActor& Person)
{
	USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const FSkeletalMeshLODRenderData& Lod = Mesh.GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[2];
	double Out = 0.0;
	for (int32 Moment = 0; Moment < 4; ++Moment)
	{
		Pose(Person, 1.0);
		Mesh.UpdateBounds();
		const FBox Box = Mesh.Bounds.GetBox();
		TArray<FMatrix44f> Joints;
		Mesh.CacheRefToLocalMatrices(Joints);
		TArray<FVector3f> Points;
		USkeletalMeshComponent::ComputeSkinnedPositions(&Mesh, Points, Joints, Lod, *Lod.GetSkinWeightVertexBuffer());
		for (const FVector3f& Point : Points)
		{
			const FVector At = Mesh.GetComponentTransform().TransformPosition(FVector(Point));
			Out = FMath::Max(Out, FMath::Sqrt(Box.ComputeSquaredDistanceToPoint(At)));
		}
	}
	Test.TestTrue(FString::Printf(TEXT("T-ENG-65 %s stands %.1f cm out of the box that decides about drawing"),
	                              *FMurimResidentsConfig::NameOf(Person.GetResident().Id), Out),
	              Out < 1.0);
}
} // namespace MurimResidentRuntime

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLevelsTest, "MurimGame.Runtime.Residents.T_ENG_65_Levels",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentLevelsTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	const TArray<FMurimResidentSpec> Shipped = ShippedCast();
	if (!TestTrue(TEXT("T-ENG-65 street and data"), Street.IsReady() && Shipped.Num() == CastSize))
	{
		return false;
	}
	for (const FMurimResidentSpec& Resident : Shipped)
	{
		if (AMurimResidentActor* Person = StandUp(*this, Street, Resident))
		{
			CheckLevels(*this, *Person);
			CheckBounds(*this, *Person);
			TestEqual(TEXT("T-ENG-65 contact shadow follows the data"), Person->GetMesh()->bCastContactShadow != 0,
			          Resident.bContactShadow);
			Person->Destroy();
		}
	}
	return !HasAnyErrors();
}

// --- In the street -------------------------------------------------------------------------------------------------

namespace MurimResidentRuntime
{
/** The first people whose models are here, standing in a row that faces a hero at the origin. */
TArray<FMurimResidentSpec> InARow(FAutomationTestBase& Test, int32 Count, double FirstCm, double StepCm)
{
	TArray<FMurimResidentSpec> Out;
	for (FMurimResidentSpec Resident : ShippedCast())
	{
		if (Out.Num() < Count &&
		    FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(FMurimResidentData::MeshPath(Resident))))
		{
			const double Side = 15.0 * (Out.Num() - 0.5 * (Count - 1));
			const FVector At = FRotator(0.0, Side, 0.0).Vector() * (FirstCm + StepCm * Out.Num());
			Resident.FeetCm = FMurimVec3{At.X, At.Y, 0.0};
			Resident.YawDeg = FRotator::NormalizeAxis(Side + 180.0);
			Out.Add(Resident);
		}
	}
	Test.TestEqual(TEXT("Imported people for this test"), Out.Num(), Count);
	return Out;
}

struct FLooks
{
	int32 Most = 0;
	TSet<int32> Who;
	bool bEyesObey = true; // Those chosen, and only those, are told to look
};

FLooks WatchLooks(const FStreet& Street, double Seconds)
{
	FLooks Out;
	Street.Watch(Seconds,
	             [&]()
	             {
		             Out.Most = FMath::Max(Out.Most, Street.Cast->GetAttention().CountLooking());
		             for (int32 Index = 0; Index < Street.Cast->GetResidents().Num(); ++Index)
		             {
			             const bool bLooks = Street.Cast->GetAttention().IsLooking(Index);
			             Out.bEyesObey &= Street.Cast->GetResidents()[Index]->GetAnim()->IsAskedToLook() == bLooks;
			             if (bLooks)
			             {
				             Out.Who.Add(Index);
			             }
		             }
	             });
	return Out;
}
} // namespace MurimResidentRuntime

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentNoticeTest, "MurimGame.Runtime.Residents.T_ENG_64_Notice",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentNoticeTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	const TArray<FMurimResidentSpec> Row = InARow(*this, 5, 260.0, 90.0);
	if (!TestTrue(TEXT("T-ENG-64 street"), Street.IsReady()) || Row.Num() != 5)
	{
		return false;
	}
	Street.Summon(CastText(Row));
	Street.Hero->PlaceAt(FVector::ZeroVector, 0.0);
	FLooks Seen = WatchLooks(Street, 40.0);
	TestEqual(TEXT("T-ENG-64 three look at once at most"), Seen.Most, 3);
	TestTrue(TEXT("T-ENG-64 the nearest three and nobody else"),
	         Seen.Who.Num() == 3 && Seen.Who.Contains(0) && Seen.Who.Contains(1) && Seen.Who.Contains(2));
	TestTrue(TEXT("T-ENG-64 eyes follow the choice"), Seen.bEyesObey);

	AActor* Wall = Street.AddBox(FVector(150.0, 0.0, 150.0), FVector(10.0, 900.0, 150.0));
	WatchLooks(Street, 0.5);
	Seen = WatchLooks(Street, 30.0);
	TestEqual(TEXT("T-ENG-64 nobody looks through a wall"), Seen.Who.Num(), 0);
	Wall->Destroy();
	Seen = WatchLooks(Street, 30.0);
	TestTrue(TEXT("T-ENG-64 without the wall they do"), Seen.Who.Num() > 0);

	Street.Mode->SetPlayMode(EMurimPlayMode::Inspection);
	WatchLooks(Street, 0.5);
	Seen = WatchLooks(Street, 30.0);
	TestEqual(TEXT("T-ENG-64 nobody looks at the free camera"), Seen.Who.Num(), 0);
	Street.Mode->SetPlayMode(EMurimPlayMode::Hero);

	Street.Hero->PlaceAt(FVector(1100.0, 0.0, 0.0), 0.0); // Behind them all, some within 8 m
	WatchLooks(Street, 0.5);
	Seen = WatchLooks(Street, 30.0);
	TestEqual(TEXT("T-ENG-64 nobody looks behind their back"), Seen.Who.Num(), 0);
	Street.Hero->PlaceAt(FVector(-600.0, 0.0, 0.0), 0.0); // The nearest is 8.3 m away
	WatchLooks(Street, 0.5);
	Seen = WatchLooks(Street, 30.0);
	TestEqual(TEXT("T-ENG-64 nobody looks past 8 m"), Seen.Who.Num(), 0);
	return !HasAnyErrors();
}

namespace MurimResidentRuntime
{
constexpr double FieldStepDeg = 15.0;

/** What one real person shows while the hero stands this far aside of the way their body faces. */
struct FShown
{
	bool bChosen = false;
	bool bFollows = false;
	double WorstDeg = 0.0;

	FShown(const FStreet& Street, int32 Index, double AsideDeg, const FPupil (&Pupils)[2])
	{
		AMurimResidentActor& Person = *Street.Cast->GetResidents()[Index];
		const FVector Way = FRotator(0.0, Person.GetActorRotation().Yaw + AsideDeg, 0.0).Vector();
		Street.Hero->PlaceAt(Person.GetActorLocation() + Way * 300.0, 0.0);
		for (int32 Frame = 0; Frame < 170; ++Frame)
		{
			Street.Cast->Tick(static_cast<float>(Dt));
			Pose(Person, Dt);
			if (Frame < 150)
			{
				continue;
			}
			const FTransform Carry = HeadCarry(*Person.GetMesh());
			const FVector Eyes = UMurimResidentSubsystem::HeroEyesCm(*Street.Hero);
			for (const FPupil& Pupil : Pupils)
			{
				const FVector From = Carry.TransformPosition(Pupil.CentreCm);
				WorstDeg = FMath::Max(WorstDeg, AngleBetween(Carry.TransformVector(Pupil.Way(*Person.GetMesh())), Eyes - From));
			}
		}
		bChosen = Street.Cast->GetAttention().IsLooking(Index);
		bFollows = Person.GetAnim()->GetGaze().bFollowsTarget;
	}
};
} // namespace MurimResidentRuntime

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentFieldTest, "MurimGame.Runtime.Residents.T_ENG_64_Field",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentFieldTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	TArray<FMurimResidentSpec> Cast = ShippedCast();
	if (!TestTrue(TEXT("T-ENG-64 street and data"), Street.IsReady() && Cast.Num() == CastSize))
	{
		return false;
	}
	for (int32 Index = 0; Index < CastSize; ++Index) // Everybody out of sight of everybody else
	{
		Cast[Index].FeetCm = FMurimVec3{1800.0 * (Index % 6) - 4500.0, 1800.0 * (Index / 6) - 2700.0, 0.0};
		Cast[Index].YawDeg = 0.0;
	}
	Street.Summon(CastText(Cast, TEXT("\"lookSec\":[60.0,60.0],\"restSec\":[0.5,0.5]")));
	if (!TestEqual(TEXT("T-ENG-64 everybody stands"), Street.Cast->GetResidents().Num(), CastSize))
	{
		return false;
	}
	for (int32 Index = 0; Index < CastSize; ++Index)
	{
		const AMurimResidentActor& Person = *Street.Cast->GetResidents()[Index];
		const USkeletalMesh& Mesh = *Person.GetMesh()->GetSkeletalMeshAsset();
		const FPupil Pupils[] = {FPupil(Mesh, Person.GetResident().Eyes, true), FPupil(Mesh, Person.GetResident().Eyes, false)};
		const double Stance = Person.GetAnim()->GetFace().StanceYawDeg;
		for (double Aside = -75.0; Aside <= 75.0; Aside += FieldStepDeg)
		{
			const double FromStance = FMath::Abs(Aside - Stance);
			const FShown Shown(Street, Index, FMath::Clamp(Aside, -74.0, 74.0), Pupils);
			const FString Who = FString::Printf(TEXT("T-ENG-64 %s with her %.0f deg aside, %.0f from the stance: chosen %d, follows %d, "
			                                         "eyes %.2f deg off"),
			                                    *FMurimResidentsConfig::NameOf(Person.GetResident().Id), Aside, FromStance,
			                                    Shown.bChosen, Shown.bFollows, Shown.WorstDeg);
			TestTrue(Who, Shown.bChosen == Shown.bFollows && (!Shown.bChosen || Shown.WorstDeg < 1.5) &&
			                  (Shown.bChosen || FromStance > 65.0));
		}
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentPlacesTest, "MurimGame.Runtime.Residents.T_ENG_64_Places",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentPlacesTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	TArray<FMurimResidentSpec> Row = InARow(*this, 3, 400.0, 60.0);
	const TArray<FMurimResidentSpec> Shipped = ShippedCast();
	if (!TestTrue(TEXT("T-ENG-64 street"), Street.IsReady() && Row.Num() == 3 && Shipped.Num() == CastSize))
	{
		return false;
	}
	FMurimResidentSpec Maker = Shipped[13]; // His stance looks 27 degrees to his left. He is the nearest, she is far to his right
	Maker.FeetCm = FMurimVec3{0.0, 250.0, 0.0};
	Maker.YawDeg = -90.0 - 68.0;
	Row.Add(Maker);
	Street.Summon(CastText(Row));
	Street.Hero->PlaceAt(FVector::ZeroVector, 0.0);
	const FLooks Seen = WatchLooks(Street, 40.0);
	const int32 Last = Street.Cast->GetResidents().Num() - 1;
	TestTrue(TEXT("T-ENG-64 somebody who cannot turn to her takes nobody's place"),
	         Last == 3 && Street.Cast->GetResidents()[Last]->GetResident().Id == 14 && !Seen.Who.Contains(Last) &&
	             Seen.Who.Num() == 3);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentPaceTest, "MurimGame.Runtime.Residents.T_ENG_64_Pace",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentPaceTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	TArray<double> Changes[3];
	const int32 Rates[] = {30, 60, 120};
	for (int32 Which = 0; Which < 3; ++Which)
	{
		const FStreet Street;
		const TArray<FMurimResidentSpec> Row = InARow(*this, 1, 300.0, 0.0);
		if (!TestTrue(TEXT("T-ENG-64 street"), Street.IsReady()) || Row.Num() != 1)
		{
			return false;
		}
		Street.Summon(CastText(Row));
		Street.Hero->PlaceAt(FVector::ZeroVector, 0.0);
		double Now = 0.0;
		bool bWas = false;
		Street.Watch(
		    60.0,
		    [&]()
		    {
			    Now += 1.0 / Rates[Which];
			    const bool bLooks = Street.Cast->GetAttention().IsLooking(0);
			    if (bLooks != bWas)
			    {
				    Changes[Which].Add(Now);
			    }
			    bWas = bLooks;
		    },
		    1.0 / Rates[Which]);
	}
	TestTrue(FString::Printf(TEXT("T-ENG-64 %d changes of attention in a minute"), Changes[0].Num()), Changes[0].Num() >= 6);
	double Worst = 0.0;
	for (int32 Which = 1; Which < 3; ++Which)
	{
		TestEqual(TEXT("T-ENG-64 as many at every frame rate"), Changes[Which].Num(), Changes[0].Num());
		for (int32 Index = 0; Index < FMath::Min(Changes[Which].Num(), Changes[0].Num()); ++Index)
		{
			Worst = FMath::Max(Worst, FMath::Abs(Changes[Which][Index] - Changes[0][Index]));
		}
	}
	TestTrue(FString::Printf(TEXT("T-ENG-64 the same schedule at 30, 60 and 120 fps within %.3f s"), Worst), Worst < 0.05);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentPauseTest, "MurimGame.Runtime.Residents.T_ENG_62_Pause",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentPauseTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	const TArray<FMurimResidentSpec> Row = InARow(*this, 1, 300.0, 0.0);
	if (!TestTrue(TEXT("T-ENG-62 street"), Street.IsReady()) || Row.Num() != 1)
	{
		return false;
	}
	Street.Summon(CastText(Row));
	AMurimResidentActor* Person = Street.Cast->GetResidents().IsEmpty() ? nullptr : Street.Cast->GetResidents()[0].Get();
	if (!TestNotNull(TEXT("T-ENG-62 somebody stands"), Person))
	{
		return false;
	}
	USkeletalMeshComponent* Mesh = Person->GetMesh();
	Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Mesh->bEnableUpdateRateOptimizations = false; // Nothing is drawn here, so everybody would count as far away
	const FName Lid(TEXT("eyeBlinkLeft"));
	const auto Step = [&]()
	{
		++GFrameCounter;
		Street.Cast->Tick(static_cast<float>(Dt));
		Mesh->TickComponent(static_cast<float>(Dt), LEVELTICK_All, nullptr);
	};
	int32 Frame = 0;
	for (; Frame < 1200 && (Mesh->GetMorphTarget(Lid) < 0.2f || Mesh->GetMorphTarget(Lid) >= 1.0f); ++Frame)
	{
		Step();
	}
	TestTrue(TEXT("T-ENG-62 caught in the middle of a blink"), Frame < 1200);
	Street.Mode->OpenPauseMenu();
	Step();
	const float Held = Mesh->GetMorphTarget(Lid);
	const FTransform Chest = Mesh->GetBoneTransform(Mesh->GetBoneIndex(TEXT("spine_05")));
	bool bStill = Held > 0.0f && Held < 1.0f;
	for (int32 Wait = 0; Wait < 120; ++Wait)
	{
		Step();
		bStill &= Mesh->GetMorphTarget(Lid) == Held &&
		          Mesh->GetBoneTransform(Mesh->GetBoneIndex(TEXT("spine_05"))).Equals(Chest, 0.0);
	}
	TestTrue(FString::Printf(TEXT("T-ENG-62 a menu holds the lid at %.2f and the breath"), Held), bStill);
	Street.Mode->ClosePauseMenu();
	for (int32 Wait = 0; Wait < 30; ++Wait)
	{
		Step();
	}
	TestTrue(TEXT("T-ENG-62 and afterwards the blink ends"), Mesh->GetMorphTarget(Lid) == 0.0f);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentSolesTest, "MurimGame.Runtime.Residents.T_ENG_61_Soles",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentSolesTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	if (!TestTrue(TEXT("T-ENG-61 street"), Street.IsReady()))
	{
		return false;
	}
	Street.Cast->SummonCast();
	Street.Cast->FinishCast();
	TestEqual(TEXT("T-ENG-61 full cast"), Street.Cast->CountResidents(), CastSize);
	int32 Count = 0;
	for (const AMurimResidentActor* Person : Street.Cast->GetResidents())
	{
		const int32 Id = Person->GetResident().Id;
		const FString Who = FMurimResidentsConfig::NameOf(Id);
		const bool bRoom = Id == 5 || Id == 7 || Id == 8 || Id == 9 || Id == 10 || Id == 12;
		TInlineComponentArray<UStaticMeshComponent*> Pieces;
		Person->GetComponents(Pieces);
		TestEqual(Who + TEXT(" only unshadowed workrooms have a contact volume"), Pieces.Num(), bRoom ? 1 : 0);
		if (!bRoom || Pieces.Num() != 1)
		{
			continue;
		}
		++Count;
		const UStaticMeshComponent& Piece = *Pieces[0];
		TestTrue(Who + TEXT(" visual only"),
		         Piece.IsRegistered() && !Piece.IsCollisionEnabled() && !Piece.GetGenerateOverlapEvents() &&
		             !Piece.CanEverAffectNavigation() && !Piece.CastShadow && !Piece.IsComponentTickEnabled());
		TestTrue(Who + TEXT(" sole material"),
		         Piece.GetStaticMesh() && Piece.GetMaterial(0) &&
		             Piece.GetMaterial(0)->GetName() == TEXT("M_SJ2_Contact"));
		const TArray<float>& Slots = Piece.GetCustomPrimitiveData().Data;
		if (!TestTrue(Who + TEXT(" both sole segments"), Slots.Num() >= 12))
		{
			continue;
		}
		TestTrue(Who + TEXT(" floor and opacity"),
		         FMath::IsNearlyEqual(double(Slots[10]), Person->GetActorLocation().Z, 0.01) && Slots[11] == 1.f);
		for (const int32 Slot : {0, 5})
		{
			const FTransform& Actor = Person->GetActorTransform();
			const FVector Heel(Slots[Slot], Slots[Slot + 1], Slots[10]);
			const FVector Toe(Slots[Slot + 2], Slots[Slot + 3], Slots[10]);
			const float Radius = Slots[Slot + 4];
			const double Side = Slot == 0 ? -1.0 : 1.0;
			TestTrue(Who + TEXT(" heel to toe, on the expected side and inside the volume"),
			         Side * Actor.InverseTransformPosition(Heel).Y > 0 &&
			             Side * Actor.InverseTransformPosition(Toe).Y > 0 &&
			             Actor.InverseTransformPosition(Toe).X > Actor.InverseTransformPosition(Heel).X &&
			             Piece.Bounds.GetBox().IsInside(Heel) && Piece.Bounds.GetBox().IsInside(Toe) &&
			             FMath::IsWithin(Radius, 2.f, 8.f));
		}
	}
	TestEqual(TEXT("T-ENG-61 all six rooms"), Count, 6);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentCastTest, "MurimGame.Runtime.Residents.T_ENG_66_Cast",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentCastTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	const TArray<FMurimResidentSpec> Shipped = ShippedCast();
	if (!TestTrue(TEXT("T-ENG-66 street and data"), Street.IsReady() && Shipped.Num() == CastSize))
	{
		return false;
	}
	const auto Places = [&Street]()
	{
		TArray<FString> Out;
		for (TActorIterator<AMurimResidentActor> It(Street.World); It; ++It)
		{
			Out.Add(FString::Printf(TEXT("%d at %s"), It->GetResident().Id, *It->GetActorTransform().ToString()));
		}
		Out.Sort();
		return Out;
	};
	Street.Cast->SummonCast();
	Street.Cast->FinishCast();
	const TArray<FString> First = Places();
	TestEqual(TEXT("T-ENG-66 24 people after the start"), First.Num(), CastSize);
	Street.Cast->SummonCast();
	Street.Cast->FinishCast();
	Street.Mode->ReturnToTitle();
	Street.Watch(0.5, []() {});
	TestTrue(TEXT("T-ENG-66 the same at the title"), Places() == First);
	Street.Mode->StartNewSession();
	Street.Mode->OpenPauseMenu();
	Street.Watch(0.5, []() {});
	Street.Mode->ClosePauseMenu();
	Street.Watch(0.5, []() {});
	TestTrue(TEXT("T-ENG-66 the same 24 in the same places after a new start"), Places() == First);

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentArrivalTest, "MurimGame.Runtime.Residents.T_ENG_66_Arrival",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentArrivalTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	if (!TestTrue(TEXT("T-ENG-66 street"), Street.IsReady()))
	{
		return false;
	}
	Street.Watch(1.0, []() {});
	TestEqual(TEXT("T-ENG-66 nobody comes before the city calls them"), Street.Cast->CountResidents(), 0);
	Street.Cast->TreatAsHomeForTest(); // From here on nothing but the tick brings them
	Street.Cast->Tick(static_cast<float>(Dt));
	FlushAsyncLoading();
	int32 Before = Street.Cast->CountResidents();
	int32 MostAtOnce = 0;
	int32 Ticks = 0;
	for (; Ticks < 60 && Street.Cast->CountResidents() < CastSize; ++Ticks)
	{
		Street.Cast->Tick(static_cast<float>(Dt));
		MostAtOnce = FMath::Max(MostAtOnce, Street.Cast->CountResidents() - Before);
		Before = Street.Cast->CountResidents();
	}
	TestTrue(FString::Printf(TEXT("T-ENG-66 the city calls its 24 by itself, %d at most in a frame, in %d frames"), MostAtOnce, Ticks),
	         Before == CastSize && MostAtOnce == 1);
	TestTrue(TEXT("T-ENG-66 and nobody is reported absent"), Street.Cast->DescribeAbsent().IsEmpty());
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentHalfwayTest, "MurimGame.Runtime.Residents.T_ENG_66_Halfway",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentHalfwayTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	if (!TestTrue(TEXT("T-ENG-66 street"), Street.IsReady()))
	{
		return false;
	}
	Street.Cast->TreatAsHomeForTest();
	Street.Cast->Tick(static_cast<float>(Dt));
	FlushAsyncLoading();
	const auto CountHeld = [&Street]()
	{
		int32 Held = 0;
		for (const AMurimResidentActor* Person : Street.Cast->GetResidents())
		{
			Held += Person->GetMesh()->bPauseAnims ? 1 : 0;
		}
		return Held;
	};
	const auto Come = [&Street](int32 Ticks)
	{
		for (int32 Tick = 0; Tick < Ticks; ++Tick)
		{
			Street.Cast->Tick(static_cast<float>(Dt));
		}
		return Street.Cast->CountResidents();
	};
	const int32 First = Come(4);
	bool bShelter = true;
	for (const AMurimResidentActor* Person : Street.Cast->GetResidents())
	{
		bShelter &= Person->GetExposure() >= 0.0f;
	}
	TestTrue(FString::Printf(TEXT("T-ENG-66 the first %d know their roof before the last has come"), First),
	         First >= 3 && First < CastSize && bShelter);
	Street.Mode->OpenPauseMenu();
	const int32 During = Come(4);
	TestTrue(FString::Printf(TEXT("T-ENG-66 a menu holds %d of %d who are there halfway"), CountHeld(), During),
	         During > First && During < CastSize && CountHeld() == During);
	Street.Mode->ClosePauseMenu();
	const int32 After = Come(4);
	TestTrue(FString::Printf(TEXT("T-ENG-66 and lets all %d go on afterwards"), After), After < CastSize && CountHeld() == 0);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentMissingTest, "MurimGame.Runtime.Residents.T_ENG_66_Missing",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentMissingTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Other; // In a test of its own: two game instances at once share their console commands
	if (!TestTrue(TEXT("T-ENG-66 street"), Other.IsReady()))
	{
		return false;
	}
	AddExpectedMessagePlain(TEXT("Residents without assets are left out: 07 Dyer (model)"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, 1);
	Other.Cast->HideAssetsForTest(7);
	Other.Cast->SummonCast();
	Other.Cast->FinishCast();
	TestTrue(TEXT("T-ENG-66 without the dyer's model the other 23 still stand"),
	         Other.Cast->CountResidents() == CastSize - 1 && !Other.Cast->FindResident(7));
	FString Absent;
	TestTrue(TEXT("T-ENG-66 and a capture is told who is missing"),
	         !MurimResidentDev::HasWholeCast(Other.World, Absent) && Absent == TEXT("07 Dyer"));
	return !HasAnyErrors();
}

// --- Meeting the hero ----------------------------------------------------------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentBumpTest, "MurimGame.Runtime.Residents.T_ENG_61_Bump",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentBumpTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	if (!TestTrue(TEXT("T-ENG-61 street"), Street.IsReady()))
	{
		return false;
	}
	Street.Settle();
	AMurimResidentActor* Person = Street.World->SpawnActor<AMurimResidentActor>(FVector(400.0, 0.0, 0.0), FRotator::ZeroRotator);
	TestTrue(TEXT("T-ENG-61 a body counts as furniture, not as ground"),
	         FMurimHeroSurface::Classify(Person->GetBody()) == EMurimHeroSurface::Furniture);
	double Highest = 0.0;
	double Nearest = 1.0e9;
	double LeastFreeCm = 1.0e9;
	double LeastPastCm = 1.0e9;
	const auto Watch = [&]()
	{
		Highest = FMath::Max(Highest, FMath::Abs(Street.Hero->GetFeetCm().Z));
		Nearest = FMath::Min(Nearest, FVector::Dist2D(Street.Hero->GetFeetCm(), Person->GetActorLocation()));
	};
	for (const double Aside : {-50.0, -20.0, -3.0, 0.0, 3.0, 20.0, 50.0})
	{
		for (const bool bSprint : {false, true})
		{
			Street.Hero->PlaceAt(FVector(0.0, Aside, 0.0), 0.0);
			FMurimHeroIntent Go;
			Go.MoveDir = FMurimVec2{1.0, 0.0};
			Go.bSprint = bSprint;
			for (int32 Frame = 0; Frame < 240; ++Frame)
			{
				Street.StepHero(Go);
				Watch();
			}
			const FVector Met = Street.Hero->GetFeetCm();
			LeastPastCm = FMath::Min(LeastPastCm, Met.X - Person->GetActorLocation().X);
			Go.MoveDir = FMurimVec2{-1.0, 0.0};
			for (int32 Frame = 0; Frame < 90; ++Frame)
			{
				Street.StepHero(Go);
				Watch();
			}
			LeastFreeCm = FMath::Min(LeastFreeCm, FVector::Dist2D(Met, Street.Hero->GetFeetCm()));
		}
	}
	TestTrue(FString::Printf(TEXT("T-ENG-61 nobody lifts her (%.1f cm)"), Highest), Highest < 5.0);
	TestTrue(FString::Printf(TEXT("T-ENG-61 she never gets into anybody (%.1f cm)"), Nearest), Nearest > 60.0);
	TestTrue(FString::Printf(TEXT("T-ENG-61 on an open street she gets past them every time (%.0f cm beyond)"), LeastPastCm),
	         LeastPastCm > 100.0);
	TestTrue(FString::Printf(TEXT("T-ENG-61 she is never caught (%.0f cm away in 1.5 s)"), LeastFreeCm), LeastFreeCm > 150.0);

	// The lens does not pump when somebody stands between it and her, or beside it
	Street.Hero->PlaceAt(FVector(600.0, 0.0, 0.0), 0.0);
	for (int32 Frame = 0; Frame < 120; ++Frame)
	{
		Street.StepHero(FMurimHeroIntent{});
	}
	const FMurimHeroCameraPose& View = Street.Hero->GetHeroCamera()->GetPose();
	TestTrue(FString::Printf(TEXT("T-ENG-61 the view keeps %.0f of %.0f cm"), View.DistanceCm, View.WantedDistanceCm),
	         View.DistanceCm > View.WantedDistanceCm - 1.0 && !View.bPulledIn);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLateTest, "MurimGame.Runtime.Residents.T_ENG_61_Late",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentLateTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	const FStreet Street;
	TArray<FMurimResidentSpec> Row = InARow(*this, 1, 0.0, 0.0);
	if (!TestTrue(TEXT("T-ENG-61 street"), Street.IsReady()) || Row.Num() != 1)
	{
		return false;
	}
	Street.Settle();
	Street.Hero->PlaceAt(FVector(6.0, 4.0, 0.0), 0.0);
	const FVector Stood = Street.Hero->GetFeetCm();
	Street.Summon(CastText(Row)); // Right where she stands
	const AMurimResidentActor* Person = Street.Cast->GetResidents().IsEmpty() ? nullptr : Street.Cast->GetResidents()[0].Get();
	if (!TestNotNull(TEXT("T-ENG-61 somebody arrives"), Person))
	{
		return false;
	}
	const auto IsSolid = [Person]() { return Person->GetBody()->GetCollisionEnabled() != ECollisionEnabled::NoCollision; };
	const auto Go = [&Street](double X, double Seconds)
	{
		FMurimHeroIntent Intent;
		Intent.MoveDir = FMurimVec2{X, 0.0};
		Street.Watch(Seconds, [&]() { Street.StepHero(Intent); });
	};
	Go(0.0, 1.0);
	TestTrue(FString::Printf(TEXT("T-ENG-61 nobody pushes her out (%.2f cm)"), FVector::Dist(Stood, Street.Hero->GetFeetCm())),
	         !IsSolid() && FVector::Dist(Stood, Street.Hero->GetFeetCm()) < 0.5);
	for (const EMurimPlayMode Seen : {EMurimPlayMode::Inspection, EMurimPlayMode::Hero})
	{
		Street.Mode->SetPlayMode(Seen);
		Street.Watch(0.5, []() {});
		TestFalse(TEXT("T-ENG-61 nor while she is parked for the free camera, nor when she is back"), IsSolid());
	}
	Go(0.0, 0.5);
	TestTrue(TEXT("T-ENG-61 and she still stands where she stood"), FVector::Dist(Stood, Street.Hero->GetFeetCm()) < 0.5);
	Go(1.0, 2.0);
	TestTrue(FString::Printf(TEXT("T-ENG-61 she walks out (%.0f cm) and only then they are solid"), Street.Hero->GetFeetCm().X),
	         IsSolid() && Street.Hero->GetFeetCm().X > 150.0);
	double Nearest = 1.0e9;
	FMurimHeroIntent Back;
	Back.MoveDir = FMurimVec2{-1.0, 0.0};
	Street.Watch(2.0,
	             [&]()
	             {
		             Street.StepHero(Back);
		             Nearest = FMath::Min(Nearest, FVector::Dist2D(Street.Hero->GetFeetCm(), Person->GetActorLocation()));
	             });
	TestTrue(FString::Printf(TEXT("T-ENG-61 and she cannot walk into them again (%.1f cm)"), Nearest), Nearest > 60.0);
	return !HasAnyErrors();
}

// --- Switches ------------------------------------------------------------------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLookCaptureTest, "MurimGame.Runtime.Residents.T_ENG_62_LookCapture",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentLookCaptureTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	FMurimScopedSettingsAndCvarGuard Guard;
	const FStreet Street;
	auto* Hooks = Street.IsReady() ? Street.Scope.GameInstance->GetSubsystem<UMurimPlaytestHookSubsystem>() : nullptr;
	FMurimResidentLooks Looks;
	if (!TestNotNull(TEXT("T-ENG-62 hooks"), Hooks) || !TestTrue(TEXT("Catalogue"), Looks.Load()))
	{
		return false;
	}
	Street.Cast->SummonCast();
	Street.Cast->FinishCast();
	const auto Run = [&](const FString& Field)
	{
		const FTempData Script(FString::Printf(TEXT("{\"schemaVersion\":1,\"kind\":\"Assert\",\"steps\":["
		                                           "{\"op\":\"resident_look\"%s}]}"), *Field));
		if (!TestTrue(TEXT("Typed look script loads"), Hooks->LoadPlaytestScriptFromFile(Script.Path)))
		{
			return false;
		}
		for (int32 Frame = 0; Frame < 30 && Hooks->IsScriptRunning(); ++Frame)
		{
			Hooks->Tick(static_cast<float>(Dt));
			++GFrameCounter;
		}
		return TestFalse(TEXT("Look step completed"), Hooks->IsScriptRunning()) && Hooks->DidScriptPass();
	};
	const int32 Model = Looks.Find(310)->Model;
	AMurimResidentActor* Person = Street.Cast->FindResident(Model);
	if (!TestNotNull(TEXT("Standing model"), Person) || !TestTrue(TEXT("Last look"), Run(TEXT(",\"lookId\":310"))))
	{
		return false;
	}
	for (const TCHAR* Field : {TEXT(""), TEXT(",\"lookId\":true"), TEXT(",\"lookId\":\"1\""), TEXT(",\"lookId\":1.5"),
	                           TEXT(",\"lookId\":0"), TEXT(",\"lookId\":311")})
	{
		TestFalse(TEXT("Invalid look fails the script"), Run(Field));
		TestEqual(TEXT("Previous look remains"), Person->GetLookId(), 310);
	}
	Pose(*Person, Dt);
	const auto State = MurimResidentDev::CaptureState(Street.World, Model);
	TestTrue(TEXT("Read back the actor, scale and model slot"),
	         State && State->GetIntegerField(TEXT("lookId")) == 310 &&
	             State->GetNumberField(TEXT("heightScale")) == Person->GetMesh()->GetRelativeScale3D().Z &&
	             State->GetArrayField(TEXT("lookSlots")).Num() == 14 &&
	             State->GetArrayField(TEXT("lookSlots")).Last()->AsNumber() == Model);
	// Another change after the hook step must be visible when the frame arrives.
	Street.Cast->ApplyLook(Model);
	Person->GetMesh()->SetCustomPrimitiveDataFloat(12, 0.25f);
	const auto Changed = MurimResidentDev::CaptureState(Street.World, Model);
	TestTrue(TEXT("Current mesh takes precedence over the request"),
	         Changed && Changed->GetIntegerField(TEXT("lookId")) == Model &&
	             Changed->GetArrayField(TEXT("lookSlots")).Num() == 14 &&
	             Changed->GetArrayField(TEXT("lookSlots"))[0]->AsNumber() == 0.25);
	TestTrue(TEXT("First original"), Run(TEXT(",\"lookId\":1")));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentSwitchTest, "MurimGame.Runtime.Residents.T_ENG_62_Switches",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentSwitchTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	FMurimScopedSettingsAndCvarGuard Guard;
	const FStreet Street;
	UMurimPlaytestHookSubsystem* Hooks =
	    Street.IsReady() ? Street.Scope.GameInstance->GetSubsystem<UMurimPlaytestHookSubsystem>() : nullptr;
	if (!TestNotNull(TEXT("T-ENG-62 hooks"), Hooks))
	{
		return false;
	}
	const FTempData Script(TEXT("{\"schemaVersion\":1,\"id\":\"RESIDENTS\",\"kind\":\"Assert\",\"steps\":["
	                            "{\"op\":\"resident_face\",\"flag\":true,\"x\":7,\"yaw\":-400,\"pitch\":12},"
	                            "{\"op\":\"resident_lod\",\"speed\":9},{\"op\":\"wait_frames\",\"frames\":30},"
	                            "{\"op\":\"resident_face\",\"flag\":false},{\"op\":\"resident_lod\",\"speed\":-1}]}"));
	const auto Run = [&](int32 Frames)
	{
		for (int32 Frame = 0; Frame < Frames && Hooks->IsScriptRunning(); ++Frame)
		{
			Hooks->Tick(static_cast<float>(Dt));
			++GFrameCounter;
		}
	};
	TestTrue(TEXT("T-ENG-62 script loads"), Hooks->LoadPlaytestScriptFromFile(Script.Path));
	Run(300);
	TestFalse(TEXT("T-ENG-62 with nobody in the world the steps fail"), Hooks->DidScriptPass());

	Street.Cast->SummonCast(); // The steps ask for the whole cast
	Street.Cast->FinishCast();
	if (!TestEqual(TEXT("T-ENG-62 everybody stands"), Street.Cast->CountResidents(), CastSize))
	{
		return false;
	}
	TestTrue(TEXT("T-ENG-62 script loads again"), Hooks->LoadPlaytestScriptFromFile(Script.Path));
	Run(25);
	const MurimResidentDev::FFace Face = MurimResidentDev::GetFace();
	TestTrue(TEXT("T-ENG-62 the face is held, with its numbers in range"),
	         Face.bHold && Face.Blink == 1.0 && Face.LookYawDeg == -90.0 && Face.LookPitchDeg == 12.0);
	TestEqual(TEXT("T-ENG-62 the level is held in range"), MurimResidentDev::GetForcedLod(), 2);
	Street.Cast->Tick(static_cast<float>(Dt));
	TestEqual(TEXT("T-ENG-62 and reaches the mesh"), Street.Cast->GetResidents()[0]->GetMesh()->GetForcedLOD(), 3);
	// A new request must not replace the last evaluated pose in the picture record. Null RHI has no rendered LOD.
	AMurimResidentActor* Subject = Street.Cast->FindResident(17);
	if (TestNotNull(TEXT("T-ENG-62 subject"), Subject))
	{
		Pose(*Subject, Dt);
		MurimResidentDev::SetFace({true, 0.5, 20.0, 0.0});
		MurimResidentDev::SetForcedLod(0);
		const TSharedPtr<FJsonObject> State = MurimResidentDev::CaptureState(Street.World, 17);
		TestTrue(TEXT("T-ENG-62 the record names the subject and reads its finished pose and component"),
		         State && State->GetNumberField(TEXT("id")) == 17 && State->GetNumberField(TEXT("forcedLod")) == 2 &&
		             State->GetNumberField(TEXT("garmentLod")) == Subject->GetMesh()->GetPredictedLODLevel() &&
		             State->GetNumberField(TEXT("blink")) == 1 &&
		             FMath::IsNearlyEqual(State->GetNumberField(TEXT("lookYawDeg")), -90.0, 0.001) &&
		             FMath::IsNearlyEqual(State->GetNumberField(TEXT("lookPitchDeg")), 12.0, 0.001));
		TestFalse(TEXT("T-ENG-62 nobody else substitutes for a missing subject"),
		          MurimResidentDev::CaptureState(Street.World, 25).IsValid());
	}
	Run(300);
	TestTrue(TEXT("T-ENG-62 the steps pass"), Hooks->DidScriptPass());
	TestTrue(TEXT("T-ENG-62 life goes on afterwards"),
	         !MurimResidentDev::GetFace().bHold && MurimResidentDev::GetForcedLod() == -1);

	const FTempData Short(TEXT("{\"schemaVersion\":1,\"id\":\"SHORT\",\"kind\":\"Assert\",\"steps\":["
	                           "{\"op\":\"resident_face\",\"flag\":true},{\"op\":\"wait_frames\",\"frames\":30},"
	                           "{\"op\":\"resident_face\",\"flag\":false},{\"op\":\"resident_lod\"}]}"));
	TestTrue(TEXT("T-ENG-62 a short script loads"), Hooks->LoadPlaytestScriptFromFile(Short.Path));
	Run(25);
	const MurimResidentDev::FFace Plain = MurimResidentDev::GetFace();
	TestTrue(TEXT("T-ENG-62 what a face step leaves out is 0"),
	         Plain.bHold && Plain.Blink == 0.0 && Plain.LookYawDeg == 0.0 && Plain.LookPitchDeg == 0.0);
	Run(300);
	TestFalse(TEXT("T-ENG-62 a level step without a level fails"), Hooks->DidScriptPass());

	// A console that keeps its own value must fail the step and not be reported as ok
	IConsoleVariable* Blink = IConsoleManager::Get().FindConsoleVariable(TEXT("murim.Residents.Blink"));
	if (TestNotNull(TEXT("T-ENG-62 the switch exists"), Blink))
	{
		Blink->SetOnChangedCallback(FConsoleVariableDelegate::CreateLambda(
		    [](IConsoleVariable* Variable)
		    {
			    if (Variable->GetFloat() != 0.25f)
			    {
				    Variable->Set(0.25f, ECVF_SetByConsole);
			    }
		    }));
		TestTrue(TEXT("T-ENG-62 script loads once more"), Hooks->LoadPlaytestScriptFromFile(Script.Path));
		Run(300);
		TestFalse(TEXT("T-ENG-62 a switch that does not take fails the step"), Hooks->DidScriptPass());
		Blink->SetOnChangedCallback(FConsoleVariableDelegate());
		TestTrue(TEXT("T-ENG-62 and takes again afterwards, over a value typed in"),
		         MurimResidentDev::SetFace({true, 0.75, 5.0, 0.0}) && MurimResidentDev::GetFace().Blink == 0.75);
		MurimResidentDev::Reset();
	}
	return !HasAnyErrors();
}

// --- The city ------------------------------------------------------------------------------------------------------

namespace MurimResidentRuntime
{
/** Ground, walls and doors round one place. */
void CheckPlace(FAutomationTestBase& Test, const UWorld& World, const FMurimResidentSpec& Resident)
{
	const FString Who = TEXT("T-ENG-61 ") + FMurimResidentsConfig::NameOf(Resident.Id);
	const FVector Feet(Resident.FeetCm.X, Resident.FeetCm.Y, Resident.FeetCm.Z);
	FHitResult Hit;
	const FCollisionQueryParams Drawn(SCENE_QUERY_STAT(MurimResidentTest), true);
	// The hulls, as bodies meet them. A Nanite floor keeps only a thinned copy of its triangles for traces, and that can
	// lie centimetres off the floor that is drawn.
	const FCollisionQueryParams Hulls(SCENE_QUERY_STAT(MurimResidentTest), false);
	double Gap = 1.0e6;
	if (World.LineTraceSingleByChannel(Hit, Feet + FVector(0.0, 0.0, 40.0), Feet - FVector(0.0, 0.0, 60.0), ECC_Pawn, Hulls))
	{
		Gap = Feet.Z - Hit.ImpactPoint.Z;
	}
	Test.TestTrue(FString::Printf(TEXT("%s stands %.1f cm above the ground, on %s"), *Who, Gap, *GetNameSafe(Hit.GetActor())),
	              FMath::Abs(Gap) <= 2.0);

	TArray<FOverlapResult> Near;
	const FCollisionShape Room = FCollisionShape::MakeCapsule(59.0f, 70.0f);
	World.OverlapMultiByObjectType(Near, Feet + FVector(0.0, 0.0, 125.0), FQuat::Identity,
	                               FCollisionObjectQueryParams(ECC_WorldStatic), Room, Drawn);
	FString Wall;
	for (const FOverlapResult& Piece : Near)
	{
		if (FMurimHeroSurface::Classify(Piece.GetComponent()) == EMurimHeroSurface::Structure)
		{
			Wall = GetNameSafe(Piece.GetComponent()->GetOwner());
		}
	}
	Test.TestTrue(FString::Printf(TEXT("%s has 60 cm to walls %s"), *Who, *Wall), Wall.IsEmpty());
	double Door = 1.0e6;
	for (TActorIterator<AMurimDoorActor> It(&World); It; ++It)
	{
		const bool bFloor = FMath::Abs(It->GetActorLocation().Z - Feet.Z) < 250.0;
		Door = bFloor ? FMath::Min(Door, FVector::Dist2D(It->GetActorLocation(), Feet)) : Door;
	}
	Test.TestTrue(FString::Printf(TEXT("%s is %.0f cm from the nearest door"), *Who, Door), Door >= 120.0);
}
} // namespace MurimResidentRuntime

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentCityTest, "MurimGame.Runtime.Residents.T_ENG_61_City",
                                 MurimResidentRuntime::Flags)
bool FMurimResidentCityTest::RunTest(const FString&)
{
	using namespace MurimResidentRuntime;
	FCity City;
	const TArray<FMurimResidentSpec> Shipped = ShippedCast();
	if (!TestTrue(TEXT("T-ENG-61 city and data"), City.Load() && Shipped.Num() == CastSize))
	{
		return false;
	}
	for (int32 Index = 0; Index < Shipped.Num(); ++Index)
	{
		CheckPlace(*this, *City.World, Shipped[Index]);
		for (int32 Other = Index + 1; Other < Shipped.Num(); ++Other)
		{
			const FMurimVec3& A = Shipped[Index].FeetCm;
			const FMurimVec3& B = Shipped[Other].FeetCm;
			TestTrue(FString::Printf(TEXT("T-ENG-61 %d and %d keep apart"), Index + 1, Other + 1),
			         FVector::Dist(FVector(A.X, A.Y, A.Z), FVector(B.X, B.Y, B.Z)) >= 60.0);
		}
	}
	UMurimResidentSubsystem* Cast = City.World->GetSubsystem<UMurimResidentSubsystem>();
	AMurimGameMode* Mode = City.World->GetAuthGameMode<AMurimGameMode>();
	if (!TestTrue(TEXT("T-ENG-61 the city has a cast and a mode"), Cast && Mode))
	{
		return false;
	}
	Cast->SummonCast();
	Cast->FinishCast();
	Mode->StartNewSession();
	Cast->Tick(0.2f);
	TestEqual(TEXT("T-ENG-66 24 people stand in the city"), Cast->CountResidents(), CastSize);
	int32 Dry = 0;
	int32 Open = 0;
	for (const AMurimResidentActor* Person : Cast->GetResidents())
	{
		const float Exposure = Person->GetExposure();
		AddInfo(FString::Printf(TEXT("%s: exposure %.1f"), *FMurimResidentsConfig::NameOf(Person->GetResident().Id), Exposure));
		TestTrue(TEXT("T-ENG-61 the shelter has been read"), Exposure >= 0.0f && Exposure <= 1.0f);
		Dry += Exposure == 0.0f ? 1 : 0;
		Open += Exposure == 1.0f ? 1 : 0;
	}
	TestTrue(FString::Printf(TEXT("T-ENG-61 %d stand dry and %d in the open"), Dry, Open), Dry > 0 && Open > 0);
	return !HasAnyErrors();
}

#endif
