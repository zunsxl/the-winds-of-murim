#include "Residents/MurimResidentSubsystem.h"
#include "../Core/MurimStartupWorldGuard.h"
#include "Animation/AnimSequence.h"
#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "MurimResidentValidator.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentData.h"
#include "Residents/MurimResidentDev.h"
#include "Residents/MurimResidentMoveData.h"

namespace
{
constexpr double LooksEverySec = 0.125; // How often people take notice. Eyes follow her every frame
constexpr double LatestSummonSec = 5.0; // Without a hero on the title, as with the inspection camera
constexpr int32 ArrivalsAFrame = 1;
constexpr int32 LastResidentId = 250; // Looks 251 to 310 are reserved for visitors
constexpr double SolidGapCm = 3.0;
constexpr uint64 AttentionSeed = 0x5A11'0424ULL;
constexpr double HeroEyeHeightCm = 157.0;
constexpr double HeroEyeAboveHeadCm = 11.0; // From the head joint to the eyes
constexpr double HeroEyeAheadCm = 8.0;

UObject* FindLoaded(const FString& ObjectPath)
{
	return FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(ObjectPath))
	           ? FSoftObjectPath(ObjectPath).TryLoad()
	           : nullptr;
}

void AddIfThere(TArray<FSoftObjectPath>& Paths, const FString& Path)
{
	if (FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(Path)))
	{
		Paths.AddUnique(FSoftObjectPath(Path));
	}
}

/** The clips of one person and the things that they carry apart from the body. */
void AddMoves(TArray<FSoftObjectPath>& Paths, const FMurimResidentMoves& Person)
{
	for (const FMurimResidentClipSpec& Clip : Person.Clips)
	{
		AddIfThere(Paths, FMurimResidentMoveData::ClipPath(Person.Id, Clip.Move));
		for (const EMurimResidentThing Thing : Clip.Carry)
		{
			if (Thing != EMurimResidentThing::None)
			{
				AddIfThere(Paths, FMurimResidentMoveData::ThingPath(Person.Id, Thing));
			}
		}
	}
}

// These six workrooms have unshadowed lamps. A standing shoe still occludes the light near the floor.
constexpr const TCHAR* ContactCube = TEXT("/Engine/BasicShapes/Cube.Cube");
constexpr const TCHAR* ContactMaterial = TEXT("/Game/Characters/Residents/Surfaces/M_SJ2_Contact.M_SJ2_Contact");

bool NeedsSoleContact(int32 Id)
{
	return Id == 5 || Id == 7 || Id == 8 || Id == 9 || Id == 10 || Id == 12;
}

/** A translucent volume uses opaque scene depth to limit occlusion to the floor near each planted sole. */
void AddSoleContact(AMurimResidentActor& Person)
{
	const int32 Id = Person.GetPopulationId();
	if (!NeedsSoleContact(Id))
	{
		return;
	}
	UStaticMesh* Cube = Cast<UStaticMesh>(FindLoaded(ContactCube));
	UMaterialInterface* Material = Cast<UMaterialInterface>(FindLoaded(ContactMaterial));
	if (!Cube || !Material)
	{
		UE_LOG(LogMurimGame, Warning, TEXT("No sole contact surface for resident %d"), Id);
		return;
	}

	auto* Contact = NewObject<UStaticMeshComponent>(&Person, TEXT("SoleContact"), RF_Transient);
	Contact->SetupAttachment(Person.GetRootComponent());
	Contact->SetMobility(EComponentMobility::Movable);
	Contact->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Contact->SetGenerateOverlapEvents(false);
	Contact->SetComponentTickEnabled(false);
	Contact->SetCanEverAffectNavigation(false);
	Contact->SetCastShadow(false);
	Contact->SetAffectDynamicIndirectLighting(false);
	Contact->SetAffectDistanceFieldLighting(false);
	Contact->bVisibleInRealTimeSkyCaptures = false;
	Contact->bVisibleInReflectionCaptures = false;
	Contact->SetStaticMesh(Cube);
	Contact->SetMaterial(0, Material);
	// The engine cube is 100 cm across. Enclose the two segments and their falloff from 4 cm below to 5 cm above.
	Contact->SetRelativeLocation(FVector(0.0, 0.0, 0.5));
	Contact->SetRelativeScale3D(FVector(0.80, 1.10, 0.09));

	Person.SetSoleContact(*Contact);
	Contact->RegisterComponent();
}
} // namespace

bool UMurimResidentSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

TStatId UMurimResidentSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimResidentSubsystem, STATGROUP_Tickables);
}

void UMurimResidentSubsystem::Deinitialize()
{
	if (Loading.IsValid())
	{
		Loading->CancelHandle();
		Loading.Reset();
	}
	Residents.Reset();
	Super::Deinitialize();
}

// --- Coming in -----------------------------------------------------------------------------------------------------

/** The two-crossing city as the player enters it. Automation tests that open it ask for the cast themselves. */
bool UMurimResidentSubsystem::IsHome() const
{
#if !UE_BUILD_SHIPPING
	if (bHomeForTest)
	{
		return true;
	}
#endif
	const UWorld* World = GetWorld();
	return !GIsAutomationTesting && World &&
	       UWorld::RemovePIEPrefix(World->GetOutermost()->GetName()) == MurimAssetPaths::CrossingsMap;
}

/** After the hero, so that the launch cover and her own loading never wait for the cast. */
bool UMurimResidentSubsystem::IsTimeToSummon(const AMurimGameMode* Mode) const
{
	const UWorld* World = GetWorld();
	if (!Mode || !World || !IsHome())
	{
		return false;
	}
	return Mode->GetHero() || Mode->GetSessionState() == EMurimGameSessionState::LiveCity ||
	       World->GetRealTimeSeconds() > LatestSummonSec;
}

void UMurimResidentSubsystem::SummonCast(const FString& OverrideDataPath, const FString& OverrideLooksPath)
{
	if (Stage != EStage::Waiting)
	{
		return;
	}
	Stage = EStage::Loading;
	FMurimResidentsConfig Config;
	FMurimResidentData::Load(Config, OverrideDataPath);
	LookCatalogue.Load(OverrideLooksPath);
	Attention.Configure(Config.Attention);
	TArray<FSoftObjectPath> Paths;
	for (const FMurimResidentSpec& Resident : Config.Residents)
	{
		for (const FString& Path : {FMurimResidentData::MeshPath(Resident), FMurimResidentData::StancePath(Resident),
		                            FMurimResidentData::WalkPath(Resident)})
		{
			AddIfThere(Paths, Path);
		}
	}
	FMurimResidentMoveData::Load(Moves);
	for (const FMurimResidentMoves& Person : Moves.People)
	{
		if (Config.Residents.ContainsByPredicate([&Person](const FMurimResidentSpec& R) { return R.Id == Person.Id; }))
		{
			AddMoves(Paths, Person);
		}
	}
	if (Config.Residents.ContainsByPredicate([](const FMurimResidentSpec& R) { return NeedsSoleContact(R.Id); }))
	{
		Paths.Emplace(ContactCube);
		Paths.Emplace(ContactMaterial);
	}
	Expected = MoveTemp(Config.Residents);
	if (!Paths.IsEmpty() && UAssetManager::IsInitialized())
	{
		Loading = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths), FStreamableDelegate(),
		                                                                 FStreamableManager::DefaultAsyncLoadPriority);
	}
}

void UMurimResidentSubsystem::FinishCast()
{
	if (Stage == EStage::Waiting && IsHome())
	{
		SummonCast();
	}
	if (Loading.IsValid() && !Loading->HasLoadCompleted())
	{
		Loading->WaitUntilComplete();
	}
	StepArrival(FMurimResidentsConfig::CastSize);
	StepBodies(GetWorld()->GetAuthGameMode<AMurimGameMode>());
}

/** Standing somebody up builds their body, so the cast does not arrive in a single frame. */
void UMurimResidentSubsystem::StepArrival(int32 Most)
{
	if (Stage == EStage::Loading && (!Loading.IsValid() || !Loading->IsLoadingInProgress()))
	{
		Stage = EStage::Arriving;
	}
	if (Stage != EStage::Arriving)
	{
		return;
	}
	for (int32 Count = 0; Count < Most && !Expected.IsEmpty(); ++Count)
	{
		const FMurimResidentSpec Next = Expected[0];
		Expected.RemoveAt(0);
		Stand(Next);
	}
	if (Expected.IsEmpty())
	{
		Stage = EStage::Standing;
		Loading.Reset(); // The actors hold their own assets now
		Attention.Reset(Residents.Num(), AttentionSeed);
		ReportMissing();
	}
}

AMurimResidentActor* UMurimResidentSubsystem::AddResident(int32 PopulationId, const FVector& FeetCm, double YawDeg)
{
	if (!IsCastReady() || PopulationId <= FMurimResidentsConfig::CastSize || PopulationId > LastResidentId ||
	    FindResident(PopulationId))
	{
		return nullptr;
	}
	const FMurimResidentLook* Look = LookCatalogue.Find(PopulationId);
	const AMurimResidentActor* Original = Look ? FindResident(Look->Model) : nullptr;
	if (!Original || Original->GetWalkCycleCm() <= 0.0)
	{
		return nullptr;
	}

	// Both walking and movement reset to these coordinates. Never send a copy back to the original's post.
	FMurimResidentSpec Resident = Original->GetResident();
	Resident.FeetCm = {FeetCm.X, FeetCm.Y, FeetCm.Z};
	Resident.YawDeg = YawDeg;
	FString Fault;
	if (!MurimResidentValidator::IsValidResident(Resident, Fault))
	{
		return nullptr;
	}
	AMurimResidentActor* Person = Stand(Resident, Look);
	if (Person)
	{
#if !UE_BUILD_SHIPPING
		// A forced detail level may already have been applied to the originals.
		Person->GetMesh()->SetForcedLOD(AppliedLod + 1);
#endif
		Attention.Reset(Residents.Num(), AttentionSeed);
		StepBodies(GetWorld()->GetAuthGameMode<AMurimGameMode>());
	}
	return Person;
}

AMurimResidentActor* UMurimResidentSubsystem::Stand(const FMurimResidentSpec& Resident,
                                                    const FMurimResidentLook* PermanentLook)
{
	// Additional residents share assets held by the original. Do not start a new load for a missing model.
	const auto Asset = [PermanentLook](const FString& Path)
	{ return PermanentLook ? FSoftObjectPath(Path).ResolveObject() : FindLoaded(Path); };
	USkeletalMesh* Shape = Cast<USkeletalMesh>(Asset(FMurimResidentData::MeshPath(Resident)));
#if !UE_BUILD_SHIPPING
	Shape = Resident.Id == HiddenId ? nullptr : Shape;
#endif
	UAnimSequence* Stance = Cast<UAnimSequence>(Asset(FMurimResidentData::StancePath(Resident)));
	if (!Shape || !Stance || Stance->GetSkeleton() != Shape->GetSkeleton())
	{
		if (!PermanentLook)
		{
			const TCHAR* const What = !Shape ? TEXT(" (model)") : TEXT(" (stance)");
			Missing.Add(FMurimResidentsConfig::NameOf(Resident.Id) + What);
		}
		return nullptr;
	}
	const int32 PopulationId = PermanentLook ? PermanentLook->Id : Resident.Id;
	FActorSpawnParameters Spawn;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Spawn.ObjectFlags |= RF_Transient;
	Spawn.Name = FName(*FString::Printf(TEXT("Resident_%02d_%s"), PopulationId, *Resident.Key));
	Spawn.NameMode = FActorSpawnParameters::ESpawnActorNameMode::Requested;
	const FVector Feet(Resident.FeetCm.X, Resident.FeetCm.Y, Resident.FeetCm.Z);
	if (AMurimResidentActor* Person =
	        GetWorld()->SpawnActor<AMurimResidentActor>(Feet, FRotator(0.0, Resident.YawDeg, 0.0), Spawn))
	{
		UAnimSequence* Walk = Cast<UAnimSequence>(Asset(FMurimResidentData::WalkPath(Resident)));
		Person->Become(Resident, Shape, Stance, Walk, PermanentLook);
		if (PermanentLook && (Person->GetLookId() != PopulationId || Person->GetWalkCycleCm() <= 0.0))
		{
			Person->Destroy();
			return nullptr;
		}
		if (Person->GetWalkCycleCm() <= 0.0)
		{
			UE_LOG(LogMurimGame, Warning, TEXT("%s has no usable walk clip and stays in place."),
			       *FMurimResidentsConfig::NameOf(Resident.Id));
		}
		if (const FMurimResidentMoves* Known = Moves.Find(Resident.Id))
		{
			Person->LearnMoves(*Known);
		}
		AddSoleContact(*Person);
		Person->SetHeld(bHeldNow);
		Person->SetSolid(false); // Until StepBodies has seen that nobody stands here
		Residents.Add(Person);
		NotYetSolid.Add(Person);
		return Person;
	}
	return nullptr;
}

void UMurimResidentSubsystem::ReportMissing()
{
	if (!Missing.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Residents without assets are left out: %s"),
		       *FString::Join(Missing, TEXT(", ")));
	}
	UE_LOG(LogMurimGame, Log, TEXT("%d residents stand in the city"), Residents.Num());
}

int32 UMurimResidentSubsystem::CountResidents() const
{
	int32 Count = 0;
	for (const AMurimResidentActor* Person : Residents)
	{
		Count += IsValid(Person) ? 1 : 0;
	}
	return Count;
}

FString UMurimResidentSubsystem::DescribeAbsent() const
{
	TArray<FString> Absent;
	for (int32 Id = 1; Id <= FMurimResidentsConfig::CastSize; ++Id)
	{
		if (!FindResident(Id))
		{
			Absent.Add(FMurimResidentsConfig::NameOf(Id));
		}
	}
	return FString::Join(Absent, TEXT(", "));
}

AMurimResidentActor* UMurimResidentSubsystem::FindResident(int32 PopulationId) const
{
	for (AMurimResidentActor* Person : Residents)
	{
		if (IsValid(Person) && Person->GetPopulationId() == PopulationId)
		{
			return Person;
		}
	}
	return nullptr;
}

bool UMurimResidentSubsystem::ApplyLook(int32 LookId)
{
	const FMurimResidentLook* Look = LookCatalogue.Find(LookId);
	if (!Look)
	{
		// Losing the catalogue must never prevent restoring the original cast.
		AMurimResidentActor* Original = FindResident(LookId);
		return Original && Original->ApplyLook({LookId, LookId});
	}
	AMurimResidentActor* Person = FindResident(Look->Model);
	return Person && Person->ApplyLook(*Look);
}

void UMurimResidentSubsystem::ResetLooks()
{
	for (AMurimResidentActor* Person : Residents)
	{
		if (IsValid(Person) && Person->GetLookId() != Person->GetPopulationId())
		{
			const int32 Model = Person->GetResident().Id;
			Person->ApplyLook({Model, Model});
		}
	}
}

// --- Every day -----------------------------------------------------------------------------------------------------

void UMurimResidentSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const UWorld* World = GetWorld();
	const AMurimGameMode* Mode = World ? World->GetAuthGameMode<AMurimGameMode>() : nullptr;
	if (Stage == EStage::Waiting && IsTimeToSummon(Mode))
	{
		SummonCast();
	}
	StepArrival(ArrivalsAFrame);
	StepBodies(Mode);
	if (!Mode)
	{
		return;
	}
	const EMurimGameSessionState State = Mode->GetSessionState();
	const bool bMenu =
	    State == EMurimGameSessionState::PauseMenu || State == EMurimGameSessionState::PassTimeModal ||
	    (State == EMurimGameSessionState::SettingsModal && Mode->GetSettingsCaller() != EMurimModalCaller::TitleScreen);
	HoldWhile(bMenu); // Also for those who came first, while others are still on their way
	ReadShelters(*Mode);
	if (Stage != EStage::Standing)
	{
		return;
	}
#if !UE_BUILD_SHIPPING
	ApplyForcedLod();
#endif
	if (!bMenu)
	{
		StepAttention(DeltaTime, *Mode);
	}
}

bool UMurimResidentSubsystem::IsClearOf(const AMurimResidentActor& Person, const AMurimHeroCharacter& Hero)
{
	const double Room =
	    Person.GetBody()->GetScaledCapsuleRadius() + Hero.GetCapsuleComponent()->GetScaledCapsuleRadius();
	const FVector Way = Hero.GetFeetCm() - Person.GetActorLocation();
	const double Tall = 2.0 * Person.GetBody()->GetScaledCapsuleHalfHeight();
	return Way.Size2D() > Room + SolidGapCm || FMath::Abs(Way.Z) > Tall + SolidGapCm;
}

void UMurimResidentSubsystem::StepBodies(const AMurimGameMode* Mode)
{
	// Also while she is parked for the inspection camera. She comes back to the same spot.
	const AMurimHeroCharacter* Hero = Mode ? Mode->GetHero() : nullptr;
	for (int32 Index = NotYetSolid.Num() - 1; Index >= 0; --Index)
	{
		AMurimResidentActor* Person = NotYetSolid[Index];
		if (IsValid(Person) && Hero && !IsClearOf(*Person, *Hero))
		{
			continue;
		}
		if (IsValid(Person))
		{
			Person->SetSolid(true);
		}
		NotYetSolid.RemoveAtSwap(Index);
	}
}

void UMurimResidentSubsystem::HoldWhile(bool bHeld)
{
	if (bHeld == bHeldNow)
	{
		return;
	}
	bHeldNow = bHeld;
	for (AMurimResidentActor* Person : Residents)
	{
		if (IsValid(Person))
		{
			Person->SetHeld(bHeld);
		}
	}
}

/** In a running session the roofs are loaded and the weather has its dry volumes. Asking earlier would wait for them.
 */
void UMurimResidentSubsystem::ReadShelters(const AMurimGameMode& Mode)
{
	if (Mode.GetSessionState() != EMurimGameSessionState::LiveCity)
	{
		return;
	}
	const UMurimTimeWeatherSubsystem* Weather = GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>();
	for (AMurimResidentActor* Person : Residents)
	{
		if (IsValid(Person) && Person->GetExposure() < 0.0f) // Once for each
		{
			Person->ReadShelter(Weather);
		}
	}
}

FVector UMurimResidentSubsystem::HeroEyesCm(const AMurimHeroCharacter& Hero)
{
	const FVector Ahead = FRotator(0.0, Hero.GetMotion().FacingYawDeg, 0.0).Vector() * HeroEyeAheadCm;
	const USkeletalMeshComponent* Mesh = Hero.GetMesh();
	const FName Head(TEXT("head"));
	if (Mesh && Mesh->GetSkeletalMeshAsset() && Mesh->GetBoneIndex(Head) != INDEX_NONE)
	{
		return Mesh->GetBoneLocation(Head) + Ahead + FVector(0.0, 0.0, HeroEyeAboveHeadCm);
	}
	return Hero.GetFeetCm() + Ahead + FVector(0.0, 0.0, HeroEyeHeightCm);
}

FMurimResidentSight UMurimResidentSubsystem::SightOf(const AMurimResidentActor& Resident,
                                                     const AMurimHeroCharacter& Hero, const FVector& EyesCm) const
{
	const FVector Way = Hero.GetFeetCm() - Resident.GetActorLocation();
	FMurimResidentSight Sight;
	Sight.DistanceCm = Way.Size();
	Sight.OffDeg = FMath::Abs(FMath::FindDeltaAngleDegrees(Resident.GetActorRotation().Yaw, Way.Rotation().Yaw));
	// Whoever cannot turn far enough from their stance does not take a place among the few who look.
	const UMurimResidentAnimInstance* Anim = Resident.GetAnim();
	if (Attention.CouldNotice(Sight) && Anim && Anim->CanLookAt(EyesCm))
	{
		// The drawn triangles, so that people see through an open shop front and not through its wall.
		FCollisionQueryParams Drawn(SCENE_QUERY_STAT(MurimResidentSight), true, &Resident);
		Drawn.AddIgnoredActor(&Hero);
		Sight.bClear = !GetWorld()->LineTraceTestByChannel(Resident.GetEyesCm(), EyesCm, ECC_Visibility, Drawn);
	}
	return Sight;
}

void UMurimResidentSubsystem::StepAttention(double DeltaSeconds, const AMurimGameMode& Mode)
{
	const AMurimHeroCharacter* Hero = Mode.IsHeroActive() ? Mode.GetHero() : nullptr;
	const FVector Eyes = Hero ? HeroEyesCm(*Hero) : FVector::ZeroVector;
	SinceLookSec += DeltaSeconds;
	const double Looks = FMath::FloorToDouble(SinceLookSec / LooksEverySec + 1.0e-6);
	if (Looks > 0.0)
	{
		Sights.Reset();
		for (const AMurimResidentActor* Person : Residents)
		{
			Sights.Add(Hero && IsValid(Person) ? SightOf(*Person, *Hero, Eyes) : FMurimResidentSight{});
		}
		Attention.Step(Looks * LooksEverySec, Sights);
		SinceLookSec -=
		    Looks * LooksEverySec; // What is left counts for the next look, or every frame rate has its own pace
	}
	for (int32 Index = 0; Index < Residents.Num(); ++Index)
	{
		UMurimResidentAnimInstance* Anim = IsValid(Residents[Index]) ? Residents[Index]->GetAnim() : nullptr;
		if (!Anim)
		{
			continue;
		}
		if (Hero && Attention.IsLooking(Index))
		{
			Anim->LookAtHero(*Hero);
		}
		else
		{
			Anim->LookAway();
		}
	}
}

#if !UE_BUILD_SHIPPING
void UMurimResidentSubsystem::ApplyForcedLod()
{
	const int32 Wanted = MurimResidentDev::GetForcedLod();
	if (Wanted == AppliedLod)
	{
		return;
	}
	AppliedLod = Wanted;
	for (AMurimResidentActor* Person : Residents)
	{
		if (IsValid(Person))
		{
			Person->GetMesh()->SetForcedLOD(Wanted + 1); // The engine counts from 1 and takes 0 for automatic
		}
	}
}
#endif
