#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Algo/Compare.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Misc/AutomationTest.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentMoveSubsystem.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Residents/MurimResidentSubsystem.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

/** T-ENG-90 keeps the original model available for previews while another resident uses it. */
namespace MurimResidentIdentity
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

/** A preview on the original actor should match the separate resident, including their detachable equipment. */
bool SameLook(const UPrimitiveComponent& A, const UPrimitiveComponent& B)
{
	const TArray<float>& Left = A.GetCustomPrimitiveData().Data;
	const TArray<float>& Right = B.GetCustomPrimitiveData().Data;
	return Left.IsValidIndex(25) && Right.IsValidIndex(25) &&
	       Algo::Compare(TConstArrayView<float>(Left.GetData() + 12, 14),
	                     TConstArrayView<float>(Right.GetData() + 12, 14));
}
} // namespace MurimResidentIdentity

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentIdentityTest, "MurimGame.Runtime.Residents.T_ENG_90_Identity",
                                 MurimResidentIdentity::Flags)
bool FMurimResidentIdentityTest::RunTest(const FString&)
{
	FMurimScopedTestWorld Street;
	auto* People = Street.World ? Street.World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	auto* Navigation = Street.World ? Street.World->GetSubsystem<UMurimResidentNavigationSubsystem>() : nullptr;
	auto* Moves = Street.World ? Street.World->GetSubsystem<UMurimResidentMoveSubsystem>() : nullptr;
	if (!TestTrue(TEXT("Cast and session controls"), People && Navigation && Moves))
	{
		return false;
	}
	const FVector Start(300.0, 500.0, 200.0);
	TestFalse(TEXT("No cast yet"), People->IsCastReady());
	TestNull(TEXT("No early arrivals"), People->AddResident(170, Start, 0.0));
	People->SummonCast();
	People->FinishCast();
	TestTrue(TEXT("Only the original cast arrives automatically"),
	         People->IsCastReady() && People->CountResidents() == FMurimResidentsConfig::CastSize);
	TestNull(TEXT("Originals have their own arrival"), People->AddResident(1, Start, 0.0));
	TestNull(TEXT("Visitor looks stay off the street"), People->AddResident(251, Start, 0.0));
	TestNull(TEXT("Bad position"), People->AddResident(170, FVector(1.0e6), 0.0));
	TestNull(TEXT("Bad heading"), People->AddResident(170, Start, 361.0));

	const struct
	{
		int32 Id;
		int32 Model;
		double Scale;
		EMurimResidentThing Thing;
	} Cases[] = {{170, 12, 0.99, EMurimResidentThing::Left},
	             {173, 1, 1.03, EMurimResidentThing::Load},
	             {174, 18, 1.0, EMurimResidentThing::Right}};
	for (const auto& Row : Cases)
	{
		const FString Who = FString::Printf(TEXT("Resident %d"), Row.Id);
		const FVector Feet = Start + FVector(120.0 * (Row.Id - 170), 0.0, 0.0);
		AMurimResidentActor* Model = People->FindResident(Row.Model);
		AMurimResidentActor* Person = People->AddResident(Row.Id, Feet, 35.0);
		if (!TestTrue(Who + TEXT(" and original stand together"), Model && Person && Person != Model))
		{
			return false;
		}
		const USkeletalMeshComponent& Mesh = *Person->GetMesh();
		TestTrue(Who + TEXT(" shares only the model"),
		         Person->GetPopulationId() == Row.Id && Person->GetResident().Id == Row.Model &&
		             Person->GetMoveFacts().Id == Row.Model && !Person->GetMoveFacts().Clips.IsEmpty() &&
		             Mesh.GetSkeletalMeshAsset() == Model->GetMesh()->GetSkeletalMeshAsset() &&
		             Person->GetAnim() != Model->GetAnim() && Model->GetPopulationId() == Row.Model);
		TestEqual(Who + TEXT(" has catalogue height"), Mesh.GetRelativeScale3D(), FVector(Row.Scale));
		TestEqual(Who + TEXT(" has a scaled stride"), Person->GetWalkCycleCm(), Model->GetWalkCycleCm() * Row.Scale,
		          0.001);
		TestEqual(Who + TEXT(" blocks"), Person->GetBody()->GetCollisionEnabled(), ECollisionEnabled::QueryOnly);
		TestEqual(Who + TEXT(" has the same clearance"), Person->GetBody()->GetScaledCapsuleRadius(),
		          Model->GetBody()->GetScaledCapsuleRadius());
		TestNull(Who + TEXT(" cannot arrive twice"), People->AddResident(Row.Id, Start, 0.0));
		TestTrue(Who + TEXT(" stays independently addressable during preview"),
		         People->ApplyLook(Row.Id) && Model->GetLookId() == Row.Id &&
		             People->FindResident(Row.Model) == Model && People->FindResident(Row.Id) == Person &&
		             Person->GetLookId() == Row.Id && MurimResidentIdentity::SameLook(Mesh, *Model->GetMesh()));
		TestFalse(Who + TEXT(" refuses a direct costume change"), Person->ApplyLook({Row.Model, Row.Model}));
		Person->PrepareThings();
		const UStaticMeshComponent* Piece = Person->GetThing(Row.Thing);
		TestTrue(Who + TEXT(" keeps the same dyes on equipment"),
		         Piece && MurimResidentIdentity::SameLook(Mesh, *Piece));
		TestTrue(Who + TEXT(" has a turn to reset"), Moves->FaceYaw(Person, 90.0));
		Person->SetActorLocationAndRotation(Feet + FVector(50.0, 0.0, 0.0), FRotator(0.0, 90.0, 0.0));
		Navigation->ResetWalks();
		const auto& Slots = Mesh.GetCustomPrimitiveData().Data;
		TestTrue(Who + TEXT(" keeps their own starting place and appearance after reset"),
		         People->FindResident(Row.Id) == Person && Person->GetActorLocation().Equals(Feet) &&
		             Person->GetActorRotation().Equals(FRotator(0.0, 35.0, 0.0)) && Person->GetLookId() == Row.Id &&
		             Slots.IsValidIndex(25) && Slots[11] == float(Row.Model) && Slots[25] == float(Row.Model) &&
		             Mesh.GetRelativeScale3D().Equals(FVector(Row.Scale)) && Model->GetLookId() == Row.Model);
	}
	TestEqual(TEXT("The originals and three permanent residents"), People->CountResidents(), 27);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentIdentityMissingTest, "MurimGame.Runtime.Residents.T_ENG_90_MissingModel",
                                 MurimResidentIdentity::Flags)
bool FMurimResidentIdentityMissingTest::RunTest(const FString&)
{
	FMurimScopedTestWorld Street;
	auto* People = Street.World ? Street.World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	if (!TestNotNull(TEXT("Cast"), People))
	{
		return false;
	}
	AddExpectedMessagePlain(TEXT("Residents without assets are left out: 12 Broker (model)"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, 1);
	People->HideAssetsForTest(12);
	People->SummonCast();
	People->FinishCast();
	TestTrue(TEXT("A missing model does not stall the rest of the cast"), People->IsCastReady());
	TestNull(TEXT("Unavailable model leaves its variants out"), People->AddResident(170, FVector::ZeroVector, 0.0));
	TestEqual(TEXT("No substitute or extra actor"), People->CountResidents(), FMurimResidentsConfig::CastSize - 1);
	return !HasAnyErrors();
}

#endif
