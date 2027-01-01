#include "Residents/MurimResidentActor.h"
#include "Animation/AnimSequence.h"
#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/HitResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Hero/MurimHeroSurface.h"
#include "MurimResidentSoles.h"
#include "Residents/MurimFooting.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentLook.h"
#include "Residents/MurimResidentMaterial.h"

namespace
{
constexpr float BodyRadiusCm = FMurimFooting::RadiusCm;
constexpr float BodyHalfHeightCm = FMurimFooting::HalfHeightCm;
constexpr double MeshYawDeg = -90.0; // The mesh faces +Y
constexpr double HeadHeightCm = 175.0;
constexpr double RoofReachCm = 3000.0;
constexpr double ShoulderCm = 25.0;
constexpr float FirstTickSec = 1.0f / 120.0f;
constexpr int32 FarLod = 2;

/** Every frame up close. The far version has no face, and there every second pose is blended. */
void PaceFarPeople(FAnimUpdateRateParameters* Rate)
{
	Rate->bShouldUseLodMap = true;
	Rate->LODToFrameSkipMap = {{0, 0}, {1, 0}, {FarLod, 1}};
}

uint64 SeedOf(int32 Id)
{
	return 0x5A11'0400ULL + static_cast<uint64>(Id) * 7919ULL;
}
} // namespace

AMurimResidentActor::AMurimResidentActor()
{
	PrimaryActorTick.bCanEverTick = false;
	SetCanBeDamaged(false);
	Ground = CreateDefaultSubobject<USceneComponent>(TEXT("Ground"));
	SetRootComponent(Ground);

	Body = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Body"));
	Body->SetupAttachment(Ground);
	Body->InitCapsuleSize(BodyRadiusCm, BodyHalfHeightCm);
	Body->SetRelativeLocation(FVector(0.0, 0.0, BodyHalfHeightCm));
	// Met like a piece of street dressing: she goes round it and never onto it, and the lens passes through.
	Body->ComponentTags.Add(MurimSceneTags::ResidentBody);
	Body->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Body->SetCollisionObjectType(ECC_WorldDynamic);
	Body->SetCollisionResponseToAllChannels(ECR_Ignore);
	Body->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Body->SetCollisionResponseToChannel(ECC_MurimGhostCamera, ECR_Block);
	Body->SetGenerateOverlapEvents(false);
	Body->SetCanEverAffectNavigation(false);
	Body->CanCharacterStepUpOn = ECB_No;

	Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(Ground);
	Mesh->SetRelativeRotation(FRotator(0.0, MeshYawDeg, 0.0));
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetGenerateOverlapEvents(false);
	Mesh->SetCanEverAffectNavigation(false);
	Mesh->SetAnimInstanceClass(UMurimResidentAnimInstance::StaticClass());
	Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	Mesh->bEnableUpdateRateOptimizations = true;
	Mesh->OnAnimUpdateRateParamsCreated.BindStatic(&PaceFarPeople);
	Mesh->SetCastShadow(true);
}

void AMurimResidentActor::Become(const FMurimResidentSpec& InResident, USkeletalMesh* Shape, UAnimSequence* Stance,
                                 UAnimSequence* Walk, const FMurimResidentLook* PermanentLook)
{
	Resident = InResident;
	PopulationId = PermanentLook ? PermanentLook->Id : Resident.Id;
	Mesh->SetCastContactShadow(Resident.bContactShadow);
	Mesh->SetCustomPrimitiveDataFloat(MurimResidentMaterial::ExposureSlot, 1.0f);
	Mesh->SetCustomPrimitiveDataFloat(MurimResidentMaterial::PersonSlot, static_cast<float>(Resident.Id));
	Mesh->SetSkeletalMeshAsset(Shape);
	SetAppearance(PermanentLook ? *PermanentLook : FMurimResidentLook{Resident.Id, Resident.Id});
	if (UMurimResidentAnimInstance* Anim = GetAnim())
	{
		Anim->Configure(Resident.Eyes, SeedOf(PopulationId), Stance, Walk);
		LearnMoves(FMurimResidentMoves{});
		// Seen for the first time, they already stand in their stance.
		// After a tick of no length the engine hands on the face before the pose exists, so this one has a length.
		Mesh->TickAnimation(FirstTickSec, false);
		Mesh->RefreshBoneTransforms();
		// The body was sent to the renderer without a face a moment ago, and the engine sends no second update for
		// somebody not yet drawn. This one goes out in the same frame, so the first that is drawn has the shapes in
		// use.
		Mesh->ClearMotionVector();
	}
}

bool AMurimResidentActor::ApplyLook(const FMurimResidentLook& Look)
{
	return PopulationId == Resident.Id && SetAppearance(Look);
}

bool AMurimResidentActor::SetAppearance(const FMurimResidentLook& Look)
{
	if (Look.Model != Resident.Id || !Look.IsValid() || !Mesh->GetSkeletalMeshAsset())
	{
		return false;
	}
	// Keep weather, face, detail level and movement intact. Zero in slot 25 selects the original maps.
	const FLinearColor Main = FLinearColor::FromSRGBColor(Look.Main);
	const FLinearColor Layer = FLinearColor::FromSRGBColor(Look.Layer);
	const FLinearColor Trim = FLinearColor::FromSRGBColor(Look.Trim);
	const float Values[] = {Main.R,
	                        Main.G,
	                        Main.B,
	                        Layer.R,
	                        Layer.G,
	                        Layer.B,
	                        Trim.R,
	                        Trim.G,
	                        Trim.B,
	                        static_cast<float>(Look.Hair),
	                        static_cast<float>(Look.Weather),
	                        static_cast<float>(Look.Wear),
	                        static_cast<float>(Look.Carry),
	                        Look.Id == Look.Model ? 0.0f : static_cast<float>(Look.Model)};
	static_assert(UE_ARRAY_COUNT(Values) == MurimResidentMaterial::LookCount);
	Mesh->SetCustomPrimitiveDataFloatArray(MurimResidentMaterial::LookSlot, TConstArrayView<float>(Values));
	// The resident's own pieces use the same bind coordinates and masks, even when set down.
	for (int32 Index = static_cast<int32>(EMurimResidentThing::Left); Index < Things.Num(); ++Index)
	{
		if (UStaticMeshComponent* Piece = Things[Index])
		{
			Piece->SetCustomPrimitiveDataFloatArray(MurimResidentMaterial::LookSlot, TConstArrayView<float>(Values));
		}
	}

	// The mesh has its origin at the soles. Its sibling capsule keeps the surveyed clearances.
	Mesh->SetRelativeScale3D(FVector(Look.Height / 100.0));
	LookId = Look.Id;
	RefreshSoleContact();
	return true;
}

UMurimResidentAnimInstance* AMurimResidentActor::GetAnim() const
{
	return Cast<UMurimResidentAnimInstance>(Mesh->GetAnimInstance());
}

FVector AMurimResidentActor::GetEyesCm() const
{
	const UMurimResidentAnimInstance* Anim = GetAnim();
	if (!Anim || !Anim->GetFace().bPosed)
	{
		return Mesh->GetComponentTransform().TransformPosition(FVector(0.0, 0.0, 2.0 * BodyHalfHeightCm - 15.0));
	}
	const FMurimResidentFace& Face = Anim->GetFace();
	return Mesh->GetComponentTransform().TransformPosition(0.5 * (Face.LeftEyeCm + Face.RightEyeCm));
}

void AMurimResidentActor::SetBodyHeight(double Cm)
{
	const float Half =
	    Cm > 0.0 ? FMath::Clamp(static_cast<float>(0.5 * Cm), BodyRadiusCm, BodyHalfHeightCm) : BodyHalfHeightCm;
	Body->SetCapsuleHalfHeight(Half);
	Body->SetRelativeLocation(FVector(0.0, 0.0, Half));
}

void AMurimResidentActor::SetSolid(bool bSolid)
{
	Body->SetCollisionEnabled(bSolid ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

double AMurimResidentActor::GetWalkCycleCm() const
{
	const UMurimResidentAnimInstance* Anim = GetAnim();
	return Anim ? Anim->GetWalkCycleCm() * Mesh->GetRelativeScale3D().Z : 0.0;
}

void AMurimResidentActor::SetSoleContact(UStaticMeshComponent& Contact)
{
	SoleContact = &Contact;
	RefreshSoleContact();
}

void AMurimResidentActor::RefreshSoleContact()
{
	using namespace MurimResidentSoles;
	static_assert(UE_ARRAY_COUNT(ById) == FMurimResidentsConfig::CastSize + 1);
	if (!SoleContact || Resident.Id < 1 || Resident.Id > FMurimResidentsConfig::CastSize)
	{
		return;
	}
	if (const UMurimResidentAnimInstance* Anim = GetAnim(); Anim && !Anim->IsStanding())
	{
		SoleContact->SetVisibility(false);
		return;
	}
	// The volume moves with the actor, but the material reads world-space endpoints on the floor.
	FTransform Pose = GetActorTransform();
	const double Scale = Mesh->GetRelativeScale3D().Z;
	Pose.MultiplyScale3D(FVector(Scale));
	const auto Shoe = [this, &Pose, Scale](const FShoe& Shape, int32 Slot)
	{
		const FVector Heel = Pose.TransformPosition(FVector(Shape.HeelX, Shape.HeelY, 0.0));
		const FVector Toe = Pose.TransformPosition(FVector(Shape.ToeX, Shape.ToeY, 0.0));
		SoleContact->SetCustomPrimitiveDataVector4(Slot, FVector4(Heel.X, Heel.Y, Toe.X, Toe.Y));
		SoleContact->SetCustomPrimitiveDataFloat(Slot + 4, static_cast<float>(Shape.Radius * Scale));
	};
	Shoe(ById[Resident.Id].Left, 0);
	Shoe(ById[Resident.Id].Right, 5);
	SoleContact->SetCustomPrimitiveDataFloat(10, static_cast<float>(Pose.GetLocation().Z));
	SoleContact->SetCustomPrimitiveDataFloat(11, 1.0f);
	SoleContact->SetVisibility(true);
}

void AMurimResidentActor::SetHeld(bool bHeld)
{
	Mesh->bPauseAnims = bHeld;
}

/** The weather's own dry volumes, or anything built above, such as an awning that has no volume. A tree is no roof. */
bool AMurimResidentActor::IsCovered(const FVector& HeadCm, const UMurimTimeWeatherSubsystem* Weather) const
{
	if (Weather && Weather->GetShelterGrid().IsPointSheltered(HeadCm.X, HeadCm.Y, HeadCm.Z))
	{
		return true;
	}
	TArray<FHitResult> Hits;
	const FCollisionQueryParams Drawn(SCENE_QUERY_STAT(MurimResidentRoof), true, this);
	GetWorld()->LineTraceMultiByObjectType(Hits, HeadCm, HeadCm + FVector(0.0, 0.0, RoofReachCm),
	                                       FCollisionObjectQueryParams(ECC_WorldStatic), Drawn);
	return Hits.ContainsByPredicate(
	    [](const FHitResult& Hit)
	    { return FMurimHeroSurface::Classify(Hit.GetComponent()) != EMurimHeroSurface::Foliage; });
}

void AMurimResidentActor::ReadShelter(const UMurimTimeWeatherSubsystem* Weather)
{
	const FVector Head = GetActorLocation() + FVector(0.0, 0.0, HeadHeightCm);
	const FVector Around[] = {FVector::ZeroVector, FVector(ShoulderCm, 0.0, 0.0), FVector(-ShoulderCm, 0.0, 0.0),
	                          FVector(0.0, ShoulderCm, 0.0), FVector(0.0, -ShoulderCm, 0.0)};
	int32 Open = 0;
	for (const FVector& Aside : Around)
	{
		Open += IsCovered(Head + Aside, Weather) ? 0 : 1;
	}
	Exposure = static_cast<float>(Open) / UE_ARRAY_COUNT(Around);
	Mesh->SetCustomPrimitiveDataFloat(MurimResidentMaterial::ExposureSlot, Exposure);
	for (UStaticMeshComponent* Thing : Things)
	{
		if (Thing && (Stations.IsEmpty() || Thing->GetAttachParent()))
		{
			Thing->SetCustomPrimitiveDataFloat(MurimResidentMaterial::ExposureSlot, Exposure);
		}
	}
}
