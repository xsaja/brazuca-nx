#pragma once
#include <cstdint>
#include <filesystem>
#include <memory>
namespace rex::filesystem{
struct FileAccess{ enum:uint32_t{kGenericRead=1,kGenericWrite=2}; };
class FileHandle{public: static std::unique_ptr<FileHandle> OpenExisting(const std::filesystem::path&,uint32_t,bool=false);
 virtual ~FileHandle()=default; virtual bool Read(size_t,void*,size_t,size_t*)=0; virtual bool Write(size_t,const void*,size_t,size_t*)=0;
 virtual bool SetLength(size_t)=0; virtual void Flush()=0; virtual bool deferred()const{return false;}
 protected: explicit FileHandle(const std::filesystem::path&p):path_(p){} std::filesystem::path path_;};}
