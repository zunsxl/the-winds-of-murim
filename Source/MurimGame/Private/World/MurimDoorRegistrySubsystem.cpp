#include "World/MurimDoorRegistrySubsystem.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimStartupWorldGuard.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Residents/MurimResidentActor.h"
#include "World/MurimDoorActor.h"

bool UMurimDoorRegistrySubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

void UMurimDoorRegistrySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	// The hero and residents spawn after world initialization. Track them once for all active doors.
	SpawnHandle = GetWorld()->AddOnActorSpawnedHandler(
	    FOnActorSpawned::FDelegate::CreateUObject(this, &UMurimDoorRegistrySubsystem::OnActorSpawned));
	UMurimConfigFileLoader::SelectCityDataForWorld(GetWorld());
	if (UMurimConfigFileLoader::GetActiveCityData() != EMurimCityData::Crossings)
	{
		EnsureOpenStorefrontsLoaded();
	}
}

void UMurimDoorRegistrySubsystem::Deinitialize()
{
	GetWorld()->RemoveOnActorSpawnedHandler(SpawnHandle);
	WalkingBodies.Reset();
	ActiveDoors.Reset();
	RegisteredDoors.Reset();
	RegisteredDoorKeys.Reset();
	DoorsById.Reset();
	OpenStorefrontBuildingIds.Reset();
	bOpenStorefrontsLoaded = false;
	Super::Deinitialize();
}

void UMurimDoorRegistrySubsystem::OnActorSpawned(AActor* Actor)
{
	UCapsuleComponent* Body = nullptr;
	if (const AMurimResidentActor* Resident = Cast<AMurimResidentActor>(Actor))
	{
		Body = Resident->GetBody();
	}
	else if (const AMurimHeroCharacter* Hero = Cast<AMurimHeroCharacter>(Actor))
	{
		Body = Hero->GetCapsuleComponent();
	}
	if (Body)
	{
		WalkingBodies.RemoveAllSwap([](const TWeakObjectPtr<UCapsuleComponent>& Entry) { return !Entry.IsValid(); });
		WalkingBodies.Add(Body);
	}
}

bool UMurimDoorRegistrySubsystem::EntersClosingSweep(const FVector& From, const FMurimDoorBody& Next) const
{
	for (const auto& Entry : ActiveDoors)
	{
		const AMurimDoorActor* Door = Entry.Get();
		if (Door && Door->EntersClosingSweep(From, Next))
		{
			return true;
		}
	}
	return false;
}

void UMurimDoorRegistrySubsystem::EnsureOpenStorefrontsLoaded() const
{
	if (bOpenStorefrontsLoaded)
	{
		return;
	}
	bOpenStorefrontsLoaded = true;
	UMurimConfigFileLoader::LoadShuangjinOpenStorefrontBuildingIds(OpenStorefrontBuildingIds);
}

#if !UE_BUILD_SHIPPING
void UMurimDoorRegistrySubsystem::SetOpenStorefrontBuildingIdsForTest(const TSet<FString>& InBuildingIds)
{
	OpenStorefrontBuildingIds = InBuildingIds;
	bOpenStorefrontsLoaded = true;
}
#endif

bool UMurimDoorRegistrySubsystem::IsOpenStorefrontId(const FString& BuildingOrDoorId) const
{
	if (BuildingOrDoorId.IsEmpty())
	{
		return false;
	}
	EnsureOpenStorefrontsLoaded();
	if (OpenStorefrontBuildingIds.Contains(BuildingOrDoorId))
	{
		return true;
	}
	const int32 DoorIdx = BuildingOrDoorId.Find(TEXT("_Door_"));
	if (DoorIdx > 0)
	{
		return OpenStorefrontBuildingIds.Contains(BuildingOrDoorId.Left(DoorIdx));
	}
	return false;
}

bool UMurimDoorRegistrySubsystem::IsOpenStorefrontAperture(const AMurimDoorActor* Door) const
{
	if (!Door)
	{
		return false;
	}
	if (Door->ActorHasTag(MurimSceneTags::OpenStorefront))
	{
		return true;
	}
	// The crossings tables list real leaves only, and a shop there may have a door beside its open counter.
	if (UMurimConfigFileLoader::GetActiveCityData() == EMurimCityData::Crossings)
	{
		return false;
	}
	const FString& DoorId = Door->GetDoorId();
	const FString& BuildingId = Door->GetBuildingId();
	const bool bIsOpenStorefrontBuilding = IsOpenStorefrontId(BuildingId) || IsOpenStorefrontId(DoorId);
	if (!bIsOpenStorefrontBuilding)
	{
		return false;
	}
	// DEC-123 / v0.2.2 §2.1: OpenStorefront buildings still have valid working [E] upper-floor/backroom doors;
	// strictly exclude only the ground-floor primary storefront bay aperture.
	if (DoorId.Contains(TEXT("_UpperDoor_"), ESearchCase::IgnoreCase) ||
	    DoorId.Contains(TEXT("_BackDoor_"), ESearchCase::IgnoreCase) ||
	    DoorId.Contains(TEXT("_InteriorDoor_"), ESearchCase::IgnoreCase))
	{
		return false;
	}
	return true;
}

void UMurimDoorRegistrySubsystem::RegisterDoor(AMurimDoorActor* Door)
{
	if (!Door)
	{
		return;
	}
	if (IsOpenStorefrontAperture(Door))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Rejected OpenStorefront non-door aperture '%s' (Building='%s')."),
		       *Door->GetDoorId(), *Door->GetBuildingId());
		if (UBoxComponent* HitBox = Door->GetInteractHitBox())
		{
			HitBox->SetCollisionResponseToChannel(ECC_MurimInteractable, ECR_Ignore);
			HitBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		return;
	}
	const FObjectKey DoorKey(Door);
	if (RegisteredDoorKeys.Contains(DoorKey))
	{
		if (Door->NeedsStep() || !Door->GetDoorModel().IsFullyClosed())
		{
			MarkDoorActive(Door);
		}
		return;
	}
	RegisteredDoorKeys.Add(DoorKey);
	RegisteredDoors.Add(Door);
	if (!Door->GetDoorId().IsEmpty())
	{
		DoorsById.Add(Door->GetDoorId(), Door);
	}
	if (Door->NeedsStep() || !Door->GetDoorModel().IsFullyClosed())
	{
		MarkDoorActive(Door);
	}
}

void UMurimDoorRegistrySubsystem::MarkDoorActive(AMurimDoorActor* Door)
{
	if (!Door || !RegisteredDoorKeys.Contains(FObjectKey(Door)))
	{
		return;
	}
	for (const TWeakObjectPtr<AMurimDoorActor>& Active : ActiveDoors)
	{
		if (Active.Get() == Door)
		{
			return;
		}
	}
	ActiveDoors.Add(Door);
}

void UMurimDoorRegistrySubsystem::UnregisterDoor(AMurimDoorActor* Door)
{
	if (Door)
	{
		RegisteredDoorKeys.Remove(FObjectKey(Door));
		if (const TWeakObjectPtr<AMurimDoorActor>* Found = DoorsById.Find(Door->GetDoorId());
		    Found && (!Found->IsValid() || Found->Get() == Door))
		{
			DoorsById.Remove(Door->GetDoorId());
		}
	}
	const auto ShouldRemove = [Door](const TWeakObjectPtr<AMurimDoorActor>& Ptr)
	{ return !Ptr.IsValid() || Ptr.Get() == Door; };
	RegisteredDoors.RemoveAll(ShouldRemove);
	ActiveDoors.RemoveAll(ShouldRemove);
}

void UMurimDoorRegistrySubsystem::StepAllDoors(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera,
                                               double DoorNudgeMarginCm)
{
	if (bPaused || ActiveDoors.IsEmpty())
	{
		return;
	}
	StepActiveDoors([&](AMurimDoorActor& Door) { Door.StepDoor(DeltaSeconds, false, ActiveCamera, DoorNudgeMarginCm); });
}

void UMurimDoorRegistrySubsystem::StepAllDoors(float DeltaSeconds, bool bPaused, const FMurimDoorBody& Body)
{
	if (bPaused || ActiveDoors.IsEmpty())
	{
		return;
	}
	StepActiveDoors([&](AMurimDoorActor& Door) { Door.StepDoor(DeltaSeconds, false, Body); });
}

void UMurimDoorRegistrySubsystem::StepActiveDoors(TFunctionRef<void(AMurimDoorActor&)> Visit)
{
	for (int32 Idx = ActiveDoors.Num() - 1; Idx >= 0; --Idx)
	{
		AMurimDoorActor* Door = ActiveDoors[Idx].Get();
		if (!Door)
		{
			ActiveDoors.RemoveAtSwap(Idx, EAllowShrinking::No);
			continue;
		}
		Visit(*Door);
		if (!Door->NeedsStep())
		{
			ActiveDoors.RemoveAtSwap(Idx, EAllowShrinking::No);
		}
	}
}

void UMurimDoorRegistrySubsystem::ResetAllDoorsToClosed()
{
	const int32 PrevCount = RegisteredDoors.Num();
	RegisteredDoors.RemoveAll([](const TWeakObjectPtr<AMurimDoorActor>& Ptr) { return !Ptr.IsValid(); });
	if (RegisteredDoors.Num() != PrevCount)
	{
		RegisteredDoorKeys.Reset();
		for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
		{
			if (const AMurimDoorActor* Door = Ptr.Get())
			{
				RegisteredDoorKeys.Add(FObjectKey(Door));
			}
		}
	}
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			if (!Door->GetDoorModel().IsFullyClosed() || Door->NeedsStep())
			{
				Door->ResetDoorToClosed();
			}
		}
	}
	ActiveDoors.Reset();
}

AMurimDoorActor* UMurimDoorRegistrySubsystem::FindDoorById(const FString& DoorId) const
{
	if (const TWeakObjectPtr<AMurimDoorActor>* Found = DoorsById.Find(DoorId))
	{
		if (AMurimDoorActor* Door = Found->Get(); Door && Door->GetDoorId() == DoorId)
		{
			return Door;
		}
	}
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			if (Door->GetDoorId() == DoorId)
			{
				return Door;
			}
		}
	}
	return nullptr;
}

TArray<AMurimDoorActor*> UMurimDoorRegistrySubsystem::GetRegisteredDoors() const
{
	TArray<AMurimDoorActor*> Out;
	Out.Reserve(RegisteredDoors.Num());
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			Out.Add(Door);
		}
	}
	return Out;
}
